import numpy as np

from src.twin.events import Event, apply_events, event_mask
from src.twin.stream import (MESSAGE_PERIOD_S, SAMPLE_RATE_HZ, SAMPLES_PER_MESSAGE,
                             MachineSimulator)
from src.twin.twin import BearingTwin


def test_event_changes_signal_only_inside_window():
    time = np.arange(20000) / SAMPLE_RATE_HZ
    healthy = np.zeros_like(time)
    changed = apply_events(healthy, time, [Event("impact", 0.3, 0.2, 1.0)],
                           fs=SAMPLE_RATE_HZ, rpm=2000, load=1.0,
                           rng=np.random.default_rng(1))
    assert np.all(changed[~event_mask(Event("impact", 0.3, 0.2, 1.0), time)] == 0)
    assert np.any(changed[event_mask(Event("impact", 0.3, 0.2, 1.0), time)] != 0)


def test_speed_ramp_changes_bpfo_frequency():
    machine = MachineSimulator(100, speed_profile="ramp", seed=2)
    start_hz = machine.defect_frequency_hz(machine.rpm_at(0))
    end_hz = machine.defect_frequency_hz(machine.rpm_at(99))
    assert end_hz > start_hz


def test_stream_chunk_shape_and_dropouts():
    complete = list(MachineSimulator(3, seed=3).stream())
    assert len(complete) == 3
    assert all(message["samples"].shape == (SAMPLES_PER_MESSAGE,) for message in complete)
    assert all(message["t"] == index * MESSAGE_PERIOD_S for index, message in enumerate(complete))
    dropped = list(MachineSimulator(20, dropout_probability=0.5, seed=3).stream())
    assert len(dropped) < 20


def test_twin_stays_healthy_on_healthy_stream():
    twin = BearingTwin()
    states = [twin.ingest(message)["state"] for message in MachineSimulator(600, seed=4).stream()]
    assert not set(states) & {"transient_event", "progressive_degradation"}


def test_twin_detects_impact_then_recovers():
    event = Event("impact", 20, 10, 2.0)
    twin = BearingTwin()
    states = [twin.ingest(message)["state"] for message in
              MachineSimulator(70, events=[event], seed=5).stream()]
    assert "transient_event" in states
    assert "recovered" in states


def test_twin_labels_progressive_fault():
    twin = BearingTwin()
    states = [twin.ingest(message)["state"] for message in
              MachineSimulator(500, progressive_start_s=30, progressive_severity=5.0, seed=6).stream()]
    assert "progressive_degradation" in states
    assert states[-1] == "progressive_degradation"
