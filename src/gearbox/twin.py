"""Gearbox twin using GMF amplitude and shaft-spaced sideband evidence."""
from __future__ import annotations

from collections import deque

import numpy as np

try:
    from components.base import Component
    from gearbox.simulator import GEAR_TEETH, SAMPLE_RATE_HZ, SAMPLES_PER_MESSAGE
    from twin.twin import (CUSUM_DRIFT, CUSUM_THRESHOLD, DATA_GAP_MULTIPLIER,
                           END_THRESHOLD, EWMA_ALPHA, HEALTHY_MESSAGES,
                           PROGRESSIVE_MIN_S, TRANSIENT_MAX_S)
except ModuleNotFoundError:
    try:
        from ..components.base import Component
        from .simulator import GEAR_TEETH, SAMPLE_RATE_HZ, SAMPLES_PER_MESSAGE
        from ..twin.twin import (CUSUM_DRIFT, CUSUM_THRESHOLD, DATA_GAP_MULTIPLIER,
                                 END_THRESHOLD, EWMA_ALPHA, HEALTHY_MESSAGES,
                                 PROGRESSIVE_MIN_S, TRANSIENT_MAX_S)
    except ImportError:
        from src.components.base import Component
        from src.gearbox.simulator import GEAR_TEETH, SAMPLE_RATE_HZ, SAMPLES_PER_MESSAGE
        from src.twin.twin import (CUSUM_DRIFT, CUSUM_THRESHOLD, DATA_GAP_MULTIPLIER,
                                   END_THRESHOLD, EWMA_ALPHA, HEALTHY_MESSAGES,
                                   PROGRESSIVE_MIN_S, TRANSIENT_MAX_S)

GMF_BASELINE_FLOOR = 1e-9  # Prevent division by zero in GMF and sideband ratios.
SCALE_FLOOR = 1e-8  # Prevent division by zero in learned baseline spread.


class GearTwin(Component):
    """Track gear mesh and sidebands using the shared component contract."""

    def __init__(self):
        self.baseline: list[tuple[float, float]] = []
        self.base_rpm: float | None = None
        self.base_gmf: float | None = None
        self.base_sideband: float | None = None
        self.scale = SCALE_FLOOR
        self.cusum = 0.0
        self.elevated_since: float | None = None
        self.ended = False
        self.previous_t: float | None = None
        self.history: deque[tuple[float, float]] = deque(maxlen=int(PROGRESSIVE_MIN_S) + 2)
        self.latest = {"time": None, "component": "gearbox", "state": "healthy",
                       "health_index": None, "reason": "Waiting for simulated gearbox messages.",
                       "gmf_ratio": None, "sideband_ratio": None}

    @staticmethod
    def _features(samples: np.ndarray, rpm: float) -> tuple[float, float]:
        x = np.asarray(samples, dtype=float)
        spectrum = np.abs(np.fft.rfft(x - x.mean()))
        freq = np.fft.rfftfreq(len(x), 1 / SAMPLE_RATE_HZ)
        shaft = rpm / 60.0
        gmf = GEAR_TEETH * shaft
        gmf_amp = float(max(spectrum[np.abs(freq - gmf) <= 2.0]))
        side_bins = np.zeros(len(freq), dtype=bool)
        for harmonic in (1, 2, 3):
            center = harmonic * gmf
            for side in (-shaft, shaft):
                side_bins |= np.abs(freq - (center + side)) <= 2.0
        side_energy = float(np.sqrt(np.sum(spectrum[side_bins] ** 2)))
        return gmf_amp, side_energy

    def ingest(self, message: dict) -> dict:
        t, rpm = float(message["t"]), float(message["rpm"])
        x = np.asarray(message["samples"], dtype=float)
        if x.shape != (SAMPLES_PER_MESSAGE,) or not np.isfinite(x).all():
            raise ValueError("GearTwin expects 20,480 finite samples")
        gap = self.previous_t is not None and t - self.previous_t > DATA_GAP_MULTIPLIER
        self.previous_t = t
        gmf_amp, side = self._features(x, rpm)
        if len(self.baseline) < HEALTHY_MESSAGES:
            self.baseline.append((gmf_amp, side))
            if len(self.baseline) == HEALTHY_MESSAGES:
                base = np.asarray(self.baseline)
                self.base_rpm = rpm
                self.base_gmf = float(np.median(base[:, 0]))
                self.base_sideband = float(np.median(base[:, 1]))
                totals = base[:, 0] / max(self.base_gmf, GMF_BASELINE_FLOOR) + base[:, 1] / max(self.base_sideband, GMF_BASELINE_FLOOR)
                self.scale = max(float(np.std(totals)), SCALE_FLOOR)
        gmf_ratio = gmf_amp / max(self.base_gmf or gmf_amp, GMF_BASELINE_FLOOR)
        side_ratio = side / max(self.base_sideband or side, GMF_BASELINE_FLOOR)
        residual = (gmf_ratio - 1) + (side_ratio - 1)
        normalized = residual / self.scale
        if len(self.baseline) >= HEALTHY_MESSAGES:
            self.cusum = max(0.0, self.cusum + normalized - CUSUM_DRIFT)
        if self.cusum >= CUSUM_THRESHOLD and self.elevated_since is None:
            self.elevated_since = t
        self.history.append((t, normalized))
        if self.elevated_since is not None and normalized <= END_THRESHOLD:
            self.elevated_since = None
            self.ended = True
            self.cusum = 0.0
        trend = False
        if len(self.history) > 1:
            hist = np.asarray(self.history)
            mask = hist[:, 0] >= t - PROGRESSIVE_MIN_S
            trend = bool(mask.sum() > 1 and np.polyfit(hist[mask, 0], hist[mask, 1], 1)[0] > 0)
        if gap:
            state, reason = "data_gap", "Gearbox message timestamp gap exceeded the expected cadence."
        elif self.elevated_since is not None:
            age = t - self.elevated_since
            if age >= PROGRESSIVE_MIN_S and trend:
                state, reason = "progressive_degradation", "Gear mesh residual remains elevated and rising."
            elif age <= TRANSIENT_MAX_S:
                state, reason = "transient_event", "Gear mesh amplitude or sideband energy rose recently."
            else:
                state, reason = "progressive_degradation", "Gear mesh residual remained elevated beyond transient duration."
        elif self.ended:
            state, reason = "recovered", "Gear mesh residual returned below the event-end threshold."
            self.ended = False
        else:
            state, reason = "healthy", "GMF amplitude and sideband energy remain near baseline."
        old = self.latest["health_index"]
        health = normalized if old is None else EWMA_ALPHA * normalized + (1 - EWMA_ALPHA) * old
        self.latest = {"time": t, "component": "gearbox", "state": state,
                       "health_index": float(health), "reason": reason,
                       "gmf_ratio": float(gmf_ratio), "sideband_ratio": float(side_ratio)}
        return self.current_condition()

    def current_condition(self) -> dict:
        return dict(self.latest)
