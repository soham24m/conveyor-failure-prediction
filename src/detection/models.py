"""Baseline-trained Mahalanobis and Isolation Forest scores and alarm rule."""
from __future__ import annotations

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

# First nine features describe amplitude, impulsiveness, and broad spectrum.
# The two defect-frequency envelope ratios are kept out to avoid double-counting
# highly targeted measurements in the general multivariate novelty score.
GENERAL_FEATURES = np.arange(9)


class MahalanobisDetector:
    def fit(self, x: np.ndarray):
        self.scaler = StandardScaler().fit(x[:, GENERAL_FEATURES])
        z = self.scaler.transform(x[:, GENERAL_FEATURES])
        self.cov = LedoitWolf().fit(z)
        return self

    def score(self, x: np.ndarray) -> np.ndarray:
        z = self.scaler.transform(x[:, GENERAL_FEATURES]) - self.cov.location_
        return np.einsum("ij,jk,ik->i", z, self.cov.precision_, z)


class ForestDetector:
    def __init__(self, seed: int = 2026): self.model = IsolationForest(n_estimators=200, random_state=seed, contamination="auto", n_jobs=1)
    def fit(self, x: np.ndarray): self.model.fit(x); return self
    def score(self, x: np.ndarray) -> np.ndarray: return -self.model.decision_function(x)


def alarm_index(scores: np.ndarray, threshold: float, consecutive: int = 5) -> int | None:
    above = np.asarray(scores) > threshold
    for i in range(consecutive-1, len(above)):
        if above[i-consecutive+1:i+1].all(): return i-consecutive+1
    return None


def baseline_threshold(scores: np.ndarray, baseline_fraction: float) -> tuple[int, float]:
    count = max(2, int(len(scores)*baseline_fraction))
    return count, float(np.mean(scores[:count]) + 3*np.std(scores[:count], ddof=0))
