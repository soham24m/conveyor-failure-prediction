import pytest

from src.components.base import Component
from src.components.machine import MachineTwin
from src.data.simulator import simulate_bearing_window
from src.gearbox.simulator import GearEvent, GearSimulator
from src.gearbox.twin import GearTwin
from src.rca.diagnose import diagnose
from src.rca.signatures import healthy_reference, signatures
from src.twin.twin import BearingTwin

SAMPLES = 20_000
RPM = 2000.0


@pytest.fixture(scope="module")
def reference():
    windows = [simulate_bearing_window("healthy", seed=800 + index, samples=SAMPLES)[0]
               for index in range(5)]
    return healthy_reference(windows, RPM)


@pytest.mark.parametrize("kind,line", [("outer_race", "bpfo"), ("inner_race", "bpfi"), ("roller", "bsf")])
def test_simulated_race_faults_raise_expected_envelope_line(kind, line, reference):
    window, _ = simulate_bearing_window(kind, severity=2.0, seed=17, samples=SAMPLES)
    value = signatures(window, RPM)[line]
    assert value > reference[line] * 1.5


@pytest.mark.parametrize("kind", ["outer_race", "inner_race", "roller", "impact", "lubrication_loss", "overload"])
def test_diagnose_names_clean_high_severity_fault(kind, reference):
    window, _ = simulate_bearing_window(kind, severity=3.0, seed=21, samples=SAMPLES)
    assert diagnose(window, RPM, reference)["likely_cause"] == kind


def test_diagnose_returns_healthy_or_inconclusive_on_healthy(reference):
    window, _ = simulate_bearing_window("healthy", seed=400, samples=SAMPLES)
    assert diagnose(window, RPM, reference)["likely_cause"] == "healthy"


def test_diagnose_is_inconclusive_when_top_scores_are_close(monkeypatch, reference):
    import src.rca.diagnose as module
    monkeypatch.setattr(module, "INCONCLUSIVE_MARGIN", 100.0)
    window, _ = simulate_bearing_window("outer_race", severity=2.0, seed=401, samples=SAMPLES)
    assert module.diagnose(window, RPM, reference)["likely_cause"] == "inconclusive"


def test_twins_implement_component_contract():
    assert isinstance(BearingTwin(), Component)
    assert isinstance(GearTwin(), Component)


def test_gear_twin_healthy_stream_and_flags_chip():
    healthy_twin = GearTwin()
    healthy = GearSimulator(40, seed=30)
    states = [healthy_twin.ingest(message)["state"] for message in healthy.stream()]
    assert not set(states) & {"transient_event", "progressive_degradation"}
    chip_twin = GearTwin()
    chip = GearSimulator(45, events=[GearEvent("tooth_crack_or_chip", 15, 30, 1.0)], seed=30)
    chip_states = [chip_twin.ingest(message)["state"] for message in chip.stream()]
    assert "transient_event" in chip_states or "progressive_degradation" in chip_states


def test_machine_twin_reports_worst_component():
    class Stub(Component):
        def __init__(self, name, state):
            self.value = {"time": 1, "component": name, "state": state,
                          "health_index": 2.0, "reason": "test"}
        def ingest(self, message):
            return self.value
        def current_condition(self):
            return dict(self.value)
    machine = MachineTwin([Stub("bearing", "healthy"), Stub("gearbox", "progressive_degradation")])
    condition = machine.machine_condition()
    assert condition["state"] == "progressive_degradation"
    assert [item["component"] for item in condition["components_not_healthy"]] == ["gearbox"]
