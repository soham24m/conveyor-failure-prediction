import numpy as np

from scripts.run_motor_twin import simulated_profile, _run_twin
from src.motor.thermal import ThermalModel, fit_thermal_model
from src.registry.registry import Registry
import pytest


def test_thermal_fit_recovers_known_normalized_parameters():
    expected = ThermalModel(alpha=0.0004, beta=0.006)
    profiles = []
    for seed in range(3):
        rng = np.random.default_rng(seed)
        current = 7 + rng.uniform(-1, 2, 500)
        coolant = 24 + rng.uniform(-1, 1, 500)
        temperature = np.empty(500); temperature[0] = 25 + seed
        for index in range(1, len(temperature)):
            temperature[index] = expected.step(temperature[index - 1], current[index - 1], coolant[index - 1])
        profiles.append({"current": current, "coolant": coolant, "temperature": temperature})
    fitted = fit_thermal_model(profiles)
    assert fitted.alpha == pytest.approx(expected.alpha, rel=1e-6)
    assert fitted.beta == pytest.approx(expected.beta, rel=1e-6)


def test_motor_twin_stays_healthy_on_healthy_simulated_profile():
    profile = simulated_profile(duration_s=240, seed=101)
    states = [row["state"] for row in _run_twin(ThermalModel(0.00035, 0.005), profile["messages"])]
    assert set(states) == {"healthy"}


def test_motor_twin_flags_simulated_cooling_loss_and_overload():
    model = ThermalModel(0.00035, 0.005)
    cooling = simulated_profile(duration_s=420, seed=102, fault="cooling_loss", severity=.6, event_start=100)
    cooling_states = [row["state"] for row in _run_twin(model, cooling["messages"])[100:]]
    assert "progressive_degradation" in cooling_states
    overload = simulated_profile(duration_s=300, seed=103, fault="overload", severity=.4, event_start=100)
    overload_states = [row["state"] for row in _run_twin(model, overload["messages"])[100:160]]
    assert "transient_event" in overload_states


def test_motor_twin_marks_temperature_dropout_as_data_gap():
    profile = simulated_profile(duration_s=240, seed=104, fault="temperature_dropout", severity=30, event_start=100)
    states = [row["state"] for row in _run_twin(ThermalModel(.00035, .005), profile["messages"])[100:130]]
    assert "data_gap" in states


def test_registry_persists_transition_and_exports_final_status(tmp_path):
    registry = Registry(tmp_path / "registry.sqlite")
    registry.register("motor", "motor", sensor_ids=["current", "tach", "temp_motor"])
    registry.update_state("motor", 2, "transient_event", 4.0, "injected", "SIMULATED")
    registry.update_state("motor", 8, "healthy", 0.0, "clear", "SIMULATED")
    registry.export_csv(tmp_path)
    assert len(registry.history("motor")) == 2
    assert (tmp_path / "final_status.csv").is_file()

