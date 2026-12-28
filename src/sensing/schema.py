"""Sensor message contracts and basic quality validation."""
from dataclasses import dataclass
import numpy as np


@dataclass
class SensorMessage:
    version: int
    sensor_id: str
    component_id: str
    t_start: float
    fs: float
    unit: str
    samples: np.ndarray
    quality_flags: list[str]


@dataclass
class FeatureMessage:
    version: int
    sensor_id: str
    component_id: str
    t_start: float
    feature_names: list[str]
    values: list[float]
    window_s: float
    unit: str = "features"
    fs: float = 1.0
    quality_flags: list[str] | None = None
    rpm: float = 2000.0
    load: float = 1.0


def validate(message: SensorMessage, catalogue: dict, previous_t: float | None = None) -> list[str]:
    """Return catalogue, finiteness, clipping, stale and timestamp gap issues."""
    issues = []
    spec = catalogue.get(message.sensor_id)
    if spec is None:
        return ["unknown_sensor"]
    if message.unit != spec["unit"]:
        issues.append("unit_mismatch")
    if not np.isclose(message.fs, spec["fs"]):
        issues.append("rate_mismatch")
    x = np.asarray(message.samples, dtype=float).reshape(-1)
    if not np.isfinite(x).all():
        issues.append("non_finite")
    low, high = spec["range"]
    if len(x) and np.mean((x <= low) | (x >= high)) > 0.01:
        issues.append("clipping")
    if len(x) >= 4 and np.mean(np.diff(x) == 0) > 0.95:
        issues.append("stale_data")
    if previous_t is not None:
        expected = max(len(x) / message.fs, 1 / message.fs)
        if message.t_start <= previous_t:
            issues.append("non_monotonic_timestamp")
        elif message.t_start - previous_t > 1.5 * expected:
            issues.append("gap")
    return issues
