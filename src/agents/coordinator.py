"""Independent channel agents and a coordinator that ranks alert candidates."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

BASELINE_COUNT = 135  # Reuse the healthy IMS baseline length used in Day 5/9.
ALERT_SIGMA = 3.0  # Alert when a channel exceeds three baseline standard deviations.
CONSECUTIVE_HITS = 3  # Require three consecutive high snapshots to reduce noise alerts.
SCALE_EPSILON = 1e-12  # Keep constant baseline channels numerically well-defined.


@dataclass
class AgentResult:
    """One channel agent's standardized scores and first sustained alarm."""
    channel: str
    scores: np.ndarray
    threshold: float
    first_alarm_index: int | None
    active: np.ndarray


class BearingAgent:
    """Monitor one sensor channel using a baseline-standardized scalar signal."""

    def __init__(self, channel: str, baseline_count: int = BASELINE_COUNT,
                 alert_sigma: float = ALERT_SIGMA,
                 consecutive_hits: int = CONSECUTIVE_HITS):
        self.channel = channel
        self.baseline_count = baseline_count
        self.alert_sigma = alert_sigma
        self.consecutive_hits = consecutive_hits

    def run(self, values: np.ndarray) -> AgentResult:
        """Fit only the initial baseline, then return scores and a latched alarm."""
        y = np.asarray(values, dtype=float).reshape(-1)
        if len(y) <= self.baseline_count or not np.isfinite(y).all():
            raise ValueError("Need finite channel data beyond the healthy baseline")
        baseline = y[:self.baseline_count]
        center = float(np.mean(baseline))
        scale = max(float(np.std(baseline, ddof=0)), SCALE_EPSILON)
        scores = (y - center) / scale
        hit = scores > self.alert_sigma
        active = np.zeros(len(y), dtype=bool)
        alarm = None
        for end in range(self.consecutive_hits - 1, len(hit)):
            if hit[end - self.consecutive_hits + 1:end + 1].all():
                alarm = end - self.consecutive_hits + 1
                active[alarm:] = True
                break
        return AgentResult(self.channel, scores, self.alert_sigma, alarm, active)


class Coordinator:
    """Collect channel messages and select the strongest currently alerting one."""

    def decide(self, results: list[AgentResult]) -> list[str | None]:
        """Return a candidate channel per snapshot, or None without an alert.

        This ranks observed channel scores; without fault labels it does not
        establish which physical bearing caused the vibration.
        """
        if not results:
            return []
        lengths = {len(result.scores) for result in results}
        if len(lengths) != 1:
            raise ValueError("All channel-agent results must have equal length")
        scores = np.vstack([result.scores for result in results])
        active = np.vstack([result.active for result in results])
        decisions: list[str | None] = []
        for t in range(scores.shape[1]):
            eligible = np.flatnonzero(active[:, t])
            if not len(eligible):
                decisions.append(None)
            else:
                winner = int(eligible[np.argmax(scores[eligible, t])])
                decisions.append(results[winner].channel)
        return decisions
