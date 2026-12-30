import pytest

from src.components.machine import MachineTwin


class StubComponent:
    def __init__(self, component, state="healthy", health=0.0):
        self.latest = {"component": component, "time": 0.0, "state": state,
                       "health_index": health, "reason": "test"}

    def current_condition(self):
        return dict(self.latest)

    def ingest(self, message):
        self.latest = {**message, "component": self.latest["component"]}
        return dict(self.latest)


def test_machine_names_single_injected_first_component_candidate():
    components = [StubComponent("motor"), StubComponent("gearbox"), StubComponent("driven_bearing")]
    machine = MachineTwin(components)
    result = machine.ingest({"motor": {"t": 1, "state": "progressive_degradation", "health_index": 50},
                             "gearbox": {"t": 1, "state": "healthy", "health_index": 0},
                             "driven_bearing": {"t": 1, "state": "healthy", "health_index": 0}})
    assert result["first_failing_candidate"] == {"component": "motor", "label": "CANDIDATE"}
    assert result["root_cause_chain"][0] == "motor overload or overheating"


def test_machine_graph_delay_and_gain_are_applied():
    motor = StubComponent("motor", "healthy")
    gearbox = StubComponent("gearbox", "progressive_degradation", 80)
    machine = MachineTwin([motor, gearbox])
    machine.latest["gearbox"] = gearbox.current_condition()
    machine.onsets["gearbox"] = 0.0
    assert not any(row["effect"] == "current_ripple" for row in machine.propagated_effects(2.9))
    effect = next(row for row in machine.propagated_effects(3.0) if row["effect"] == "current_ripple")
    assert effect["intensity"] == pytest.approx(0.28)


def test_overlapping_sources_make_machine_evidence_inconclusive():
    components = [StubComponent("motor"), StubComponent("gearbox")]
    machine = MachineTwin(components)
    machine.latest = {"motor": {"component": "motor", "time": 10, "state": "progressive_degradation", "health_index": 40},
                      "gearbox": {"component": "gearbox", "time": 12, "state": "progressive_degradation", "health_index": 40}}
    machine.onsets = {"motor": 10.0, "gearbox": 12.0}
    output = machine.machine_condition()
    assert output["state"] == "inconclusive"
    assert output["first_failing_candidate"] is None
