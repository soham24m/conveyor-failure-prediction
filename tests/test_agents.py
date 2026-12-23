import numpy as np

from src.agents.coordinator import BearingAgent, Coordinator
from src.agents.leakage_simulation import simulate_leakage


def test_channel_agent_alarms_after_three_high_samples():
    values = np.r_[np.zeros(135), np.zeros(4), np.full(5, 2.0)]
    result = BearingAgent("channel_1").run(values)
    assert result.first_alarm_index == 139
    assert result.active[139:].all()


def test_coordinator_ranks_alerting_channel_only():
    quiet = BearingAgent("quiet").run(np.zeros(142))
    noisy_values = np.r_[np.zeros(135), np.zeros(2), np.full(5, 3.0)]
    loud = BearingAgent("loud").run(noisy_values)
    choice = Coordinator().decide([quiet, loud])
    assert choice[-1] == "loud"


def test_synthetic_connected_coordinator_selects_injected_source():
    result = simulate_leakage(0.8, seed=17)
    assert result["coordinator_source_accuracy"] > 0.95
    assert result["independent_false_alert_channels"] > 0
