"""Health index built from the existing six-feature IMS IsolationForest."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from detection.models import ForestDetector

BASELINE_SNAPSHOTS = 135  # First 135 observations define the healthy reference.
EWMA_ALPHA = 0.15  # Smooth short-term score noise while retaining trend changes.
BASELINE_SCALE_EPSILON = 1e-12  # Prevent division by zero for a constant baseline score.
FEATURE_COLUMNS = ["rms", "peak", "kurtosis", "crest_factor", "skewness", "envelope_energy"]


def health_index(features: pd.DataFrame, interval_hours: float = 1 / 6) -> pd.Series:
    """Return baseline-fitted log anomaly score, EWMA-smoothed, by elapsed hours.

    The score is standardized with the healthy baseline, passed through softplus
    (log(1+exp(z))) to ensure positivity, then log10-transformed. IsolationForest
    scores can be negative, so this monotone positive mapping avoids undefined
    logarithms. Center and scale are learned from the first 135 snapshots only.
    """
    missing = set(FEATURE_COLUMNS) - set(features.columns)
    if missing:
        raise ValueError(f"Missing required feature columns: {sorted(missing)}")
    x = features[FEATURE_COLUMNS].to_numpy(dtype=float)
    if len(x) <= BASELINE_SNAPSHOTS or not np.isfinite(x).all():
        raise ValueError("Need finite features for more than 135 snapshots")
    detector = ForestDetector(seed=2024).fit(x[:BASELINE_SNAPSHOTS])
    raw_score = detector.score(x)
    baseline = raw_score[:BASELINE_SNAPSHOTS]
    center = float(np.median(baseline))
    scale = max(float(np.std(baseline)), BASELINE_SCALE_EPSILON)
    standardized = (raw_score - center) / scale
    transformed = np.log10(np.logaddexp(0.0, standardized))
    smoothed = pd.Series(transformed).ewm(alpha=EWMA_ALPHA, adjust=False).mean()
    smoothed.index = pd.Index(np.arange(len(x)) * interval_hours, name="time_h")
    smoothed.name = "health_index"
    return smoothed


def load_health_index(feature_path: str | Path, interval_hours: float = 1 / 6) -> pd.Series:
    """Load the existing IMS feature CSV and calculate the health index."""
    return health_index(pd.read_csv(feature_path), interval_hours=interval_hours)
