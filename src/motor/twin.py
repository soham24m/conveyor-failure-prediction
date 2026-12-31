"""SIMULATED thermal residual MotorTwin using named CUSUM and hysteresis rules."""
from __future__ import annotations

from collections import deque

import numpy as np

try:
    from components.base import Component
except ModuleNotFoundError:
    from ..components.base import Component

from .thermal import ThermalModel

MOTOR_BASELINE_MESSAGES = 60
MOTOR_EWMA_ALPHA = 0.12
MOTOR_CUSUM_DRIFT = 0.5
MOTOR_CUSUM_THRESHOLD = 150.0
MOTOR_CLEAR_CUSUM_THRESHOLD = 2.0
MOTOR_CLEAR_RESIDUAL_Z = 0.5
MOTOR_CLEAR_MESSAGES = 5
MOTOR_RESIDUAL_SCALE_FLOOR_C = 0.08
MOTOR_OVERLOAD_CURRENT_RATIO = 1.15
MOTOR_TREND_WINDOW_S = 90.0
MOTOR_PROGRESSIVE_MIN_S = 45.0
MOTOR_STUCK_MESSAGES = 10
MOTOR_STUCK_EPSILON_C = 1e-7
MOTOR_DATA_GAP_MULTIPLIER = 1.5


class MotorTwin(Component):
    """Compare measured winding temperature with a first-order thermal model.

    How it decides: learn MOTOR_BASELINE_MESSAGES residuals, accumulate positive
    normalized residuals to MOTOR_CUSUM_THRESHOLD, and clear only after
    MOTOR_CLEAR_MESSAGES satisfy both named hysteresis thresholds. High current
    is transient; a sustained rising residual is progressive degradation.
    """

    def __init__(self, model: ThermalModel):
        self.model = model
        self.previous_time = None
        self.previous_current = None
        self.previous_coolant = None
        self.predicted_temperature = None
        self.baseline_residuals: list[float] = []
        self.baseline_currents: list[float] = []
        self.residual_mean = 0.0
        self.residual_scale = MOTOR_RESIDUAL_SCALE_FLOOR_C
        self.cusum = 0.0
        self.elevated_since = None
        self.clear_count = 0
        self.ended = False
        self.residual_history: deque[tuple[float, float]] = deque(maxlen=int(MOTOR_TREND_WINDOW_S) + 2)
        self.temperature_history: deque[float] = deque(maxlen=MOTOR_STUCK_MESSAGES)
        self.latest = {"time": None, "component": "motor", "state": "healthy", "health_index": 0.0,
                       "reason": "Waiting for motor measurements.", "predicted_temperature": None,
                       "residual": None, "smoothed_residual": None}

    def ingest(self, message: dict) -> dict:
        t = float(message["t"])
        current = message.get("current")
        temperature = message.get("temperature")
        speed = message.get("speed")
        coolant = message.get("coolant", 25.0)
        load = message.get("load", 0.0)
        if current is None or temperature is None or speed is None or coolant is None:
            self.previous_time = t
            self.latest = {**self.latest, "time": t, "state": "data_gap",
                           "reason": "Motor current, speed, temperature, or coolant is missing."}
            return self.current_condition()
        current = float(current); temperature = float(temperature); speed = float(speed); coolant = float(coolant)
        gap = self.previous_time is not None and t - self.previous_time > MOTOR_DATA_GAP_MULTIPLIER
        self.previous_time = t
        self.temperature_history.append(temperature)
        if len(self.temperature_history) == MOTOR_STUCK_MESSAGES and np.ptp(self.temperature_history) <= MOTOR_STUCK_EPSILON_C:
            self.latest = {**self.latest, "time": t, "state": "data_gap", "reason": "Temperature sensor is stuck."}
            return self.current_condition()
        if self.predicted_temperature is None:
            prediction = temperature
            residual = 0.0
        else:
            dt = max(1e-6, t - (self.latest["time"] if self.latest["time"] is not None else t - 1.0))
            prediction = self.model.step(self.predicted_temperature, self.previous_current, self.previous_coolant, dt)
            residual = temperature - prediction
        self.predicted_temperature = prediction
        self.previous_current = current
        self.previous_coolant = coolant
        if len(self.baseline_residuals) < MOTOR_BASELINE_MESSAGES:
            self.baseline_residuals.append(residual)
            self.baseline_currents.append(current)
            if len(self.baseline_residuals) == MOTOR_BASELINE_MESSAGES:
                self.residual_mean = float(np.median(self.baseline_residuals))
                self.residual_scale = max(float(np.std(self.baseline_residuals)), MOTOR_RESIDUAL_SCALE_FLOOR_C)
        normalized = (residual - self.residual_mean) / self.residual_scale
        if len(self.baseline_residuals) >= MOTOR_BASELINE_MESSAGES:
            self.cusum = max(0.0, self.cusum + normalized - MOTOR_CUSUM_DRIFT)
        if self.cusum >= MOTOR_CUSUM_THRESHOLD and self.elevated_since is None:
            self.elevated_since = t
        if (self.elevated_since is not None and self.cusum <= MOTOR_CLEAR_CUSUM_THRESHOLD
                and normalized <= MOTOR_CLEAR_RESIDUAL_Z):
            self.clear_count += 1
            if self.clear_count >= MOTOR_CLEAR_MESSAGES:
                self.elevated_since = None; self.cusum = 0.0; self.clear_count = 0; self.ended = True
        else:
            self.clear_count = 0
        old_smoothed = self.latest.get("smoothed_residual")
        smoothed = residual if old_smoothed is None else MOTOR_EWMA_ALPHA * residual + (1 - MOTOR_EWMA_ALPHA) * old_smoothed
        self.residual_history.append((t, smoothed))
        trend = False
        if len(self.residual_history) >= 3:
            values = np.asarray(self.residual_history)
            trend = float(np.polyfit(values[:, 0], values[:, 1], 1)[0]) > 0
        baseline_current = float(np.median(self.baseline_currents)) if self.baseline_currents else current
        overloaded = len(self.baseline_currents) >= MOTOR_BASELINE_MESSAGES and current > baseline_current * MOTOR_OVERLOAD_CURRENT_RATIO
        if gap:
            state, reason = "data_gap", "Motor measurement timestamp gap exceeded the expected cadence."
        elif overloaded:
            state, reason = "transient_event", "Motor current is above the healthy baseline overload ratio."
        elif self.elevated_since is not None and t - self.elevated_since >= MOTOR_PROGRESSIVE_MIN_S and trend:
            state, reason = "progressive_degradation", "Positive thermal residual is sustained and rising."
        elif self.elevated_since is not None:
            state, reason = "transient_event", "Thermal residual CUSUM crossed its named threshold."
        elif self.ended:
            state, reason = "recovered", "Thermal residual returned below the named hysteresis clear thresholds."
            self.ended = False
        else:
            state, reason = "healthy", "Measured temperature follows the fitted thermal response."
        self.latest = {"time": t, "component": "motor", "state": state,
                       "health_index": float(smoothed / self.residual_scale), "reason": reason,
                       "predicted_temperature": float(prediction), "measured_temperature": temperature,
                       "residual": float(residual), "smoothed_residual": float(smoothed),
                       "current": current, "speed": speed, "load": float(load), "cusum": float(self.cusum),
                       "label": message.get("label", "SIMULATED")}
        return self.current_condition()

    def current_condition(self) -> dict:
        return dict(self.latest)
