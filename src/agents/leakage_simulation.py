"""Controlled four-channel fault-leakage simulation for the coordinator demo."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .coordinator import BearingAgent, Coordinator

CHANNEL_COUNT = 4  # Simulate four sensor channels, matching 2nd_test column count.
FAULT_CHANNEL = 1  # Use an interior channel so the injected fault has two neighbors.
FAULT_AMPLITUDE = 6.0  # Fixed injected anomaly score for the demo scenario.
NOISE_STD = 0.5  # Assumed independent score noise in each simulated channel.
WINDOW_COUNT = 240  # Number of synthetic snapshots in one trial.
FAULT_START = 160  # Fault begins after the healthy synthetic baseline.
TRIAL_COUNT = 100  # Repetitions stabilize the reported simulation proportions.
COUPLING_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)  # Tested leakage fractions.
RANDOM_SEED = 20261223  # Fixed seed makes the illustrative run reproducible.


def neighbor_matrix(channel_count: int = CHANNEL_COUNT) -> np.ndarray:
    """Return row-normalized path neighbors for a simple sensor-chain assumption."""
    adjacency = np.zeros((channel_count, channel_count), dtype=float)
    for channel in range(channel_count):
        if channel > 0:
            adjacency[channel, channel - 1] = 1.0
        if channel + 1 < channel_count:
            adjacency[channel, channel + 1] = 1.0
    degree = adjacency.sum(axis=1)
    return np.divide(adjacency, degree[:, None], out=np.zeros_like(adjacency), where=degree[:, None] > 0)


def simulate_leakage(coupling: float, seed: int, *, channel_count: int = CHANNEL_COUNT,
                     fault_channel: int = FAULT_CHANNEL) -> dict:
    """Compare independent alerts with coordinator ranking for one known source.

    Leakage is a synthetic score-space assumption: a fraction of a fault score
    appears in directly neighboring channels. It is not estimated from IMS data.
    """
    if not 0 <= coupling < 1:
        raise ValueError("coupling must be in [0, 1)")
    rng = np.random.default_rng(seed)
    latent = rng.normal(0.0, NOISE_STD, (WINDOW_COUNT, channel_count))
    latent[FAULT_START:, fault_channel] += FAULT_AMPLITUDE
    mix = np.eye(channel_count) + coupling * neighbor_matrix(channel_count)
    observed = latent @ mix.T
    results = [BearingAgent(f"channel_{c + 1}").run(observed[:, c]) for c in range(channel_count)]
    independent_alerts = [r.first_alarm_index is not None for r in results]
    decisions = Coordinator().decide(results)
    post_decisions = [d for d in decisions[FAULT_START:] if d is not None]
    coordinator_accuracy = (float(np.mean([d == f"channel_{fault_channel + 1}" for d in post_decisions]))
                            if post_decisions else 0.0)
    independent_false_channels = sum(independent_alerts) - int(independent_alerts[fault_channel])
    return {
        "coupling": coupling,
        "independent_alerted_channels": int(sum(independent_alerts)),
        "independent_false_alert_channels": int(independent_false_channels),
        "coordinator_source_accuracy": coordinator_accuracy,
        "coordinator_candidate_snapshots": len(post_decisions),
    }


def run_sweep() -> pd.DataFrame:
    """Aggregate fixed-grid leakage simulations over reproducible trials."""
    rows = []
    for coupling in COUPLING_GRID:
        results = [simulate_leakage(coupling, RANDOM_SEED + trial) for trial in range(TRIAL_COUNT)]
        rows.append({
            "coupling": coupling,
            "mean_independent_alerted_channels": float(np.mean([r["independent_alerted_channels"] for r in results])),
            "mean_independent_false_alert_channels": float(np.mean([r["independent_false_alert_channels"] for r in results])),
            "coordinator_source_accuracy": float(np.mean([r["coordinator_source_accuracy"] for r in results])),
            "trials": TRIAL_COUNT,
            "assumption": "synthetic neighbor score leakage; not measured IMS coupling",
        })
    return pd.DataFrame(rows)
