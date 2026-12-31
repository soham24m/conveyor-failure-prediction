"""Gearbox twin using GMF amplitude and shaft-spaced sideband evidence."""
from __future__ import annotations

from collections import deque

import numpy as np

try:
    from components.base import Component
    from gearbox.simulator import SAMPLES_PER_MESSAGE
    from gearbox.features import gear_features
    from twin.twin import (CUSUM_DRIFT, CUSUM_THRESHOLD, DATA_GAP_MULTIPLIER,
                           END_THRESHOLD, EWMA_ALPHA, HEALTHY_MESSAGES,
                           PROGRESSIVE_MIN_S, TRANSIENT_MAX_S)
except ModuleNotFoundError:
    try:
        from ..components.base import Component
        from .simulator import SAMPLES_PER_MESSAGE
        from .features import gear_features
        from ..twin.twin import (CUSUM_DRIFT, CUSUM_THRESHOLD, DATA_GAP_MULTIPLIER,
                                 END_THRESHOLD, EWMA_ALPHA, HEALTHY_MESSAGES,
                                 PROGRESSIVE_MIN_S, TRANSIENT_MAX_S)
    except ImportError:
        from src.components.base import Component
        from src.gearbox.simulator import SAMPLES_PER_MESSAGE
        from src.gearbox.features import gear_features
        from src.twin.twin import (CUSUM_DRIFT, CUSUM_THRESHOLD, DATA_GAP_MULTIPLIER,
                                   END_THRESHOLD, EWMA_ALPHA, HEALTHY_MESSAGES,
                                   PROGRESSIVE_MIN_S, TRANSIENT_MAX_S)

GMF_BASELINE_FLOOR = 1e-9  # Prevent division by zero in GMF and sideband ratios.
SCALE_FLOOR = 1e-8  # Prevent division by zero in learned baseline spread.


class GearTwin(Component):
    """Track gear mesh and sidebands using the shared component contract.

    How it decides: learn a ten-message healthy baseline for GMF, sideband,
    FM4, and sideband-level factor, then accumulate normalized positive evidence
    using the shared CUSUM_DRIFT/CUSUM_THRESHOLD and hysteresis constants.
    """

    def __init__(self):
        self.baseline: list[tuple[float, float]] = []
        self.base_rpm: float | None = None
        self.base_gmf: float | None = None
        self.base_sideband: float | None = None
        self.base_fm4: float | None = None
        self.base_slf: float | None = None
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
    def _features(samples: np.ndarray, rpm: float) -> tuple[float, float, float, float]:
        details = gear_features(samples, rpm)
        return details["gmf"], details["sideband"], details["fm4"], details["sideband_level_factor"]

    def ingest(self, message: dict) -> dict:
        t, rpm = float(message["t"]), float(message["rpm"])
        if "feature_values" in message:
            details = message["feature_values"]
            gmf_amp, side, fm4, slf = (float(details[key]) for key in
                ("gmf", "sideband", "fm4", "sideband_level_factor"))
        else:
            x = np.asarray(message["samples"], dtype=float)
            if x.shape != (SAMPLES_PER_MESSAGE,) or not np.isfinite(x).all():
                raise ValueError("GearTwin expects 20,480 finite samples")
            gmf_amp, side, fm4, slf = self._features(x, rpm)
        gap = self.previous_t is not None and t - self.previous_t > DATA_GAP_MULTIPLIER
        self.previous_t = t
        if len(self.baseline) < HEALTHY_MESSAGES:
            self.baseline.append((gmf_amp, side, fm4, slf))
            if len(self.baseline) == HEALTHY_MESSAGES:
                base = np.asarray(self.baseline)
                self.base_rpm = rpm
                self.base_gmf = float(np.median(base[:, 0]))
                self.base_sideband = float(np.median(base[:, 1]))
                self.base_fm4 = float(np.median(base[:, 2]))
                self.base_slf = float(np.median(base[:, 3]))
                totals = base[:, 0] / max(self.base_gmf, GMF_BASELINE_FLOOR) + base[:, 1] / max(self.base_sideband, GMF_BASELINE_FLOOR)
                self.scale = max(float(np.std(totals)), SCALE_FLOOR)
        gmf_ratio = gmf_amp / max(self.base_gmf or gmf_amp, GMF_BASELINE_FLOOR)
        side_ratio = side / max(self.base_sideband or side, GMF_BASELINE_FLOOR)
        fm4_ratio = fm4 / max(self.base_fm4 or fm4, GMF_BASELINE_FLOOR)
        slf_ratio = slf / max(self.base_slf or slf, GMF_BASELINE_FLOOR)
        residual = (gmf_ratio - 1) + (side_ratio - 1) + .1*(fm4_ratio-1) + .1*(slf_ratio-1)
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
                       "gmf_ratio": float(gmf_ratio), "sideband_ratio": float(side_ratio),
                       "fm4_ratio": float(fm4_ratio), "sideband_level_factor_ratio": float(slf_ratio)}
        return self.current_condition()

    def current_condition(self) -> dict:
        return dict(self.latest)

    def ingest_features(self, message) -> dict:
        """Consume edge-computed gearbox indicators with shared twin state logic."""
        details = dict(zip(message.feature_names, message.values))
        return self.ingest({"t": message.t_start, "rpm": message.rpm,
                            "feature_values": details})
