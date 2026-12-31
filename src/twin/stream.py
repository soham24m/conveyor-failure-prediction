"""Simulate machine-to-twin messages; this is not a real network connection."""
from __future__ import annotations

from collections.abc import Iterator

import numpy as np
import pandas as pd

from .events import Event, apply_events

SAMPLE_RATE_HZ = 20_000  # Assumed sample rate for the virtual accelerometer.
SAMPLES_PER_MESSAGE = 20_480  # Required payload length, approximately one second.
MESSAGE_PERIOD_S = 1.0  # Assumed gateway message cadence in machine time.
BASE_RPM = 2000.0  # Assumed bearing shaft speed for the demo.
RAMP_RPM_PER_MINUTE = 20.0  # Assumed slow optional speed-ramp rate.
BASE_LOAD = 1.0  # Normalized assumed load for the demonstration.
BASE_NOISE_STD = 0.20  # Assumed healthy vibration noise level.
SHAFT_AMPLITUDE = 0.30  # Assumed healthy shaft-harmonic amplitude.
DROP_PROBABILITY = 0.0  # Default no dropout; tests and demos can override this.
OUTER_RACE_ORDER = 3.58  # Assumed BPFO/shaft-speed order for the virtual bearing.
RESONANCE_HZ = 4000.0  # Assumed structural resonance in the simulated signal.


class MachineSimulator:
    """Generate one-second-like vibration messages for an assumed running bearing.

    ``stream`` stands in for machine-to-twin data transfer: it yields timestamped
    chunks as a gateway might, but uses a local Python generator and no network.
    """

    def __init__(self, duration_s: int, *, events: list[Event] | None = None,
                 progressive_start_s: float | None = None, progressive_severity: float = 1.0,
                 speed_profile: str = "constant", dropout_probability: float = DROP_PROBABILITY,
                 seed: int = 2026, base_rpm: float = BASE_RPM, base_load: float = BASE_LOAD,
                 noise_std: float = BASE_NOISE_STD):
        if duration_s <= 0 or not 0 <= dropout_probability < 1:
            raise ValueError("duration_s must be positive and dropout_probability in [0, 1)")
        if speed_profile not in {"constant", "ramp"}:
            raise ValueError("speed_profile must be 'constant' or 'ramp'")
        self.duration_s = duration_s
        self.events = events or []
        self.progressive_start_s = progressive_start_s
        self.progressive_severity = progressive_severity
        self.speed_profile = speed_profile
        self.dropout_probability = dropout_probability
        self.base_rpm = float(base_rpm)
        self.base_load = float(base_load)
        self.noise_std = float(noise_std)
        self.rng = np.random.default_rng(seed)

    def rpm_at(self, time_s: float) -> float:
        """Return constant rpm or the named slow ramp profile."""
        if self.speed_profile == "ramp":
            return self.base_rpm + RAMP_RPM_PER_MINUTE * time_s / 60.0
        return self.base_rpm

    def defect_frequency_hz(self, rpm: float) -> float:
        """Return assumed BPFO from current shaft speed, so a ramp shifts BPFO."""
        return OUTER_RACE_ORDER * rpm / 60.0

    def ground_truth_events(self) -> pd.DataFrame:
        """Return SIMULATED event truth, including the optional progressive fault."""
        rows = [{"kind": event.kind, "start_s": event.start_s, "end_s": event.end_s,
                 "severity": event.severity} for event in self.events]
        if self.progressive_start_s is not None:
            rows.append({"kind": "progressive_fault", "start_s": self.progressive_start_s,
                         "end_s": float(self.duration_s), "severity": self.progressive_severity})
        return pd.DataFrame(rows, columns=["kind", "start_s", "end_s", "severity"])

    def stream(self) -> Iterator[dict]:
        """Yield timestamped sample chunks; skipped messages remain visible as gaps."""
        for second in range(self.duration_s):
            if self.rng.random() < self.dropout_probability:
                continue
            t0 = second * MESSAGE_PERIOD_S
            rpm = self.rpm_at(t0)
            load = self.base_load
            t = t0 + np.arange(SAMPLES_PER_MESSAGE) / SAMPLE_RATE_HZ
            shaft_hz = rpm / 60.0
            x = (SHAFT_AMPLITUDE * np.sin(2 * np.pi * shaft_hz * t)
                 + self.rng.normal(0, self.noise_std, SAMPLES_PER_MESSAGE))
            bpfo_hz = self.defect_frequency_hz(rpm)
            x += 0.05 * np.maximum(0, np.sin(2 * np.pi * bpfo_hz * t)) * np.sin(2 * np.pi * RESONANCE_HZ * t)
            if self.progressive_start_s is not None and t0 >= self.progressive_start_s:
                age = t0 - self.progressive_start_s
                growth = self.progressive_severity * np.expm1(age / 300.0) / 10.0  # Assumed gradual envelope.
                x += growth * np.maximum(0, np.sin(2 * np.pi * bpfo_hz * t)) * np.sin(2 * np.pi * RESONANCE_HZ * t)
            x = apply_events(x, t, self.events, fs=SAMPLE_RATE_HZ, rpm=rpm, load=load, rng=self.rng)
            yield {"t": t0, "rpm": rpm, "load": load, "samples": x.astype(np.float32)}
