"""Small lumped motor thermal model with profile-level least-squares fitting.

The observed equation is dT/dt = (a*I^2 - b*(T-Tcool))/C. Temperature/current
data identify only a/C and b/C without an independent thermal-capacity
measurement. This model fixes normalized C=1 and fits those two ratios.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SIMULATED_ALPHA = 0.00035  # SIMULATED normalized copper-loss heating coefficient, degC/(A^2 s).
SIMULATED_BETA = 0.005  # SIMULATED cooling coefficient, 1/s; tau is 200 s.
NORMALIZED_CAPACITY = 1.0  # Capacity scale is not identifiable from temperature/current alone.
MIN_COEFFICIENT = 1e-10


@dataclass(frozen=True)
class ThermalModel:
    alpha: float
    beta: float
    capacity: float = NORMALIZED_CAPACITY

    @property
    def time_constant_s(self) -> float:
        return self.capacity / self.beta

    def step(self, temperature, current, coolant, dt=1.0, beta_scale=1.0):
        """Forward-Euler update using the model's normalized thermal balance."""
        derivative = (self.alpha * float(current) ** 2
                      - self.beta * beta_scale * (float(temperature) - float(coolant))) / self.capacity
        return float(temperature) + float(dt) * derivative

    def predict(self, current, coolant, initial_temperature, dt=1.0):
        current = np.asarray(current, dtype=float)
        coolant = np.asarray(coolant, dtype=float)
        prediction = np.empty(len(current), dtype=float)
        prediction[0] = float(initial_temperature)
        for index in range(1, len(current)):
            prediction[index] = self.step(prediction[index - 1], current[index - 1], coolant[index - 1], dt)
        return prediction


def fit_thermal_model(profiles: list[dict]) -> ThermalModel:
    """Fit alpha and beta from several whole training profiles by least squares."""
    design = []; target = []
    for profile in profiles:
        current = np.asarray(profile["current"], dtype=float)
        coolant = np.asarray(profile["coolant"], dtype=float)
        temperature = np.asarray(profile["temperature"], dtype=float)
        dt = float(profile.get("dt", 1.0))
        if not (len(current) == len(coolant) == len(temperature)) or len(current) < 3:
            raise ValueError("each thermal profile needs equal current/coolant/temperature arrays")
        if not np.isfinite(current).all() or not np.isfinite(coolant).all() or not np.isfinite(temperature).all():
            raise ValueError("thermal training profiles must be finite")
        design.append(np.column_stack([current[:-1] ** 2,
                                       -(temperature[:-1] - coolant[:-1])]) * dt)
        target.append(np.diff(temperature))
    coefficients, *_ = np.linalg.lstsq(np.vstack(design), np.concatenate(target), rcond=None)
    alpha, beta = (max(float(value), MIN_COEFFICIENT) for value in coefficients)
    return ThermalModel(alpha=alpha, beta=beta)


def fit_rmse(model: ThermalModel, profile: dict) -> float:
    prediction = model.predict(profile["current"], profile["coolant"], profile["temperature"][0],
                               float(profile.get("dt", 1.0)))
    observed = np.asarray(profile["temperature"], dtype=float)
    return float(np.sqrt(np.mean((observed[1:] - prediction[1:]) ** 2)))
