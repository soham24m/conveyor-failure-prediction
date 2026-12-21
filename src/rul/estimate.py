"""Transparent straight-line RUL estimate from a rising anomaly score."""
from __future__ import annotations
import numpy as np


def estimate_rul(scores: np.ndarray, alarm: int, fail_level: float, interval_hours: float,
                 smoothing_window: int = 5) -> dict:
    """Smooth scores, fit from alarm through present, and extrapolate to fail level."""
    y = np.asarray(scores, dtype=float)
    smooth = np.convolve(y, np.ones(smoothing_window)/smoothing_window, mode="same")
    start = max(0, alarm)
    x = np.arange(start, len(y), dtype=float)
    slope, intercept = np.polyfit(x, smooth[start:], 1) if len(x) >= 2 else (0., smooth[start])
    remaining = (fail_level - (slope*(len(y)-1)+intercept))/slope if slope > 0 else np.inf
    return {"rul_hours": max(0., float(remaining*interval_hours)) if np.isfinite(remaining) else None,
            "slope_per_snapshot": float(slope), "fail_level": float(fail_level),
            "smoothed_scores": smooth.tolist()}
