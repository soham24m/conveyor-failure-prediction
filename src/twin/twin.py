"""Simple stateful digital twin driven by streamed simulated vibration chunks."""
from __future__ import annotations

from collections import deque

import numpy as np

try:
    from common import features
except ModuleNotFoundError:
    from ..common import features
from .stream import MESSAGE_PERIOD_S, SAMPLE_RATE_HZ, OUTER_RACE_ORDER
try:
    from components.base import Component
except ModuleNotFoundError:
    from ..components.base import Component

HEALTHY_MESSAGES = 10  # Learn expected healthy level from the first ten messages.
EWMA_ALPHA = 0.15  # Smooth the residual health index across messages.
CUSUM_DRIFT = 0.5  # Assumed one-sided CUSUM allowance in baseline-standardized units.
CUSUM_THRESHOLD = 30.0  # Assumed evidence threshold tuned to suppress accumulated healthy-noise alerts.
END_THRESHOLD = 1.0  # Assumed residual level below which a detected episode can end.
TRANSIENT_MAX_S = 120.0  # Assumed maximum duration for a transient classification.
PROGRESSIVE_MIN_S = 300.0  # Assumed sustained-rise duration for progressive classification.
DATA_GAP_MULTIPLIER = 1.5  # A timestamp gap larger than this many periods sets data_gap.
NOISE_SCALE_EPSILON = 1e-8  # Prevent zero scale for a constant synthetic baseline.


class BearingTwin(Component):
    """Update a current-condition summary from each incoming machine message.

    How it decides: learn HEALTHY_MESSAGES baseline windows; add positive
    normalized residual evidence to a one-sided CUSUM with CUSUM_DRIFT; alarm
    at CUSUM_THRESHOLD. END_THRESHOLD clears an event, while duration and trend
    constants distinguish transient from progressive behavior.
    """

    def __init__(self):
        self.baseline_rms: list[float] = []
        self.baseline_residuals: list[float] = []
        self.base_rpm: float | None = None
        self.base_load: float | None = None
        self.base_expected: float | None = None
        self.residual_scale: float = NOISE_SCALE_EPSILON
        self.cusum: float = 0.0
        self.elevated_since: float | None = None
        self.episode_ended_at: float | None = None
        self.history: deque[tuple[float, float]] = deque(maxlen=int(PROGRESSIVE_MIN_S) + 2)
        self.latest: dict = {"time": None, "component": "bearing", "rpm": None, "health_index": None,
                             "residual": None, "state": "healthy",
                             "reason": "Waiting for simulated machine messages.", "features": None}
        self.previous_t: float | None = None
        self.detected = False

    def ingest(self, message: dict) -> dict:
        """Consume one gateway-like message and update state and residual."""
        t = float(message["t"])
        rpm = float(message["rpm"])
        load = float(message["load"])
        if "feature_values" in message:
            feature_vector = np.asarray(message["feature_values"], dtype=float)
            if feature_vector.shape != (6,) or not np.isfinite(feature_vector).all():
                raise ValueError("feature-fed messages require six finite bearing features")
        else:
            samples = np.asarray(message["samples"], dtype=float)
            if samples.shape != (20480,) or not np.isfinite(samples).all():
                raise ValueError("message samples must contain 20,480 finite values")
            feature_vector = features(samples, SAMPLE_RATE_HZ, OUTER_RACE_ORDER * rpm / 60.0)
        gap = self.previous_t is not None and t - self.previous_t > DATA_GAP_MULTIPLIER * MESSAGE_PERIOD_S
        self.previous_t = t
        measured_rms = float(feature_vector[0])
        physics_factor = (rpm / self.base_rpm if self.base_rpm else 1.0) * np.sqrt(load / self.base_load if self.base_load else 1.0)
        expected = (self.base_expected * physics_factor) if self.base_expected is not None else measured_rms
        residual = measured_rms - expected
        if len(self.baseline_rms) < HEALTHY_MESSAGES:
            self.baseline_rms.append(measured_rms)
            self.baseline_residuals.append(residual)
            if len(self.baseline_rms) == HEALTHY_MESSAGES:
                self.base_rpm = float(rpm)
                self.base_load = float(load)
                self.base_expected = float(np.mean(self.baseline_rms))
                # Baseline spread is based on RMS variation across healthy messages.
                self.residual_scale = max(float(np.std(self.baseline_rms, ddof=0)), NOISE_SCALE_EPSILON)
                expected = self.base_expected
                residual = measured_rms - expected
        normalized = residual / self.residual_scale
        if len(self.baseline_rms) >= HEALTHY_MESSAGES:
            self.cusum = max(0.0, self.cusum + normalized - CUSUM_DRIFT)
        if self.cusum >= CUSUM_THRESHOLD and self.elevated_since is None:
            self.elevated_since = t
            self.detected = True
        self.history.append((t, normalized))
        if self.elevated_since is not None and normalized <= END_THRESHOLD:
            self.episode_ended_at = t
            self.elevated_since = None
            self.cusum = 0.0
        trend_positive = False
        if len(self.history) >= 2:
            arr = np.asarray(self.history)
            long_window = arr[:, 0] >= t - PROGRESSIVE_MIN_S
            if long_window.sum() >= 2:
                trend_positive = np.polyfit(arr[long_window, 0], arr[long_window, 1], 1)[0] > 0
        if gap:
            state, reason = "data_gap", "A message timestamp gap exceeded the expected cadence."
        elif self.elevated_since is not None:
            age = t - self.elevated_since
            if age >= PROGRESSIVE_MIN_S and trend_positive:
                state, reason = "progressive_degradation", "Residual stayed elevated and its long-window trend is rising."
            elif age <= TRANSIENT_MAX_S:
                state, reason = "transient_event", "Residual rose recently and remains elevated."
            else:
                state, reason = "progressive_degradation", "Residual remained elevated beyond the transient duration range."
        elif self.episode_ended_at is not None:
            state, reason = "recovered", "Residual returned below the event-end threshold after an alarm."
            self.episode_ended_at = None
        else:
            state, reason = "healthy", "Residual is within the learned healthy range."
        old_health = self.latest["health_index"]
        health = normalized if old_health is None else EWMA_ALPHA * normalized + (1 - EWMA_ALPHA) * old_health
        self.latest = {"time": t, "component": "bearing", "rpm": rpm, "health_index": float(health),
                       "residual": float(residual), "state": state, "reason": reason,
                       "features": feature_vector.tolist()}
        return self.current_condition()

    def ingest_features(self, message) -> dict:
        """Consume edge features with the same state logic as raw-fed input."""
        vals = dict(zip(message.feature_names, message.values))
        ordered = [vals[name] for name in
                   ("rms", "peak", "kurtosis", "crest_factor", "skewness", "envelope_energy")]
        return self.ingest({"t": message.t_start, "rpm": message.rpm, "load": message.load,
                            "feature_values": ordered})

    def current_condition(self) -> dict:
        """Return latest condition fields, including the reusable feature vector."""
        return dict(self.latest)
