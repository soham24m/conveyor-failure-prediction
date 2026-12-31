"""Fast local API, float32 transport, and ground-truth separation checks."""
import asyncio
import base64

import numpy as np
from fastapi.testclient import TestClient

from src.conveyor.simulator import ConveyorEvent, ConveyorSimulator
from src.conveyor.twin import ConveyorTwin
from src.gui.simulator_app.main import app as simulator_app
from src.gui.simulator_app.main import STATE as simulator_state
from src.gui.twin_app.main import _consume, _read_truth
from src.gui.twin_app.main import app as twin_app
from src.gui.twin_app.main import STATE as twin_state


def test_simulator_control_fault_and_truth_routes():
    with TestClient(simulator_app) as client:
        client.post("/control", json={"action": "reset"})
        assert client.post("/control", json={"action": "run", "rpm": 1800, "time_scale": 5}).json()["running"]
        injected = client.post("/faults", json={"component": "driven_bearing", "kind": "bearing_impact",
                                                "start_offset": 0, "duration": 8, "severity": .6}).json()
        assert injected["ok"]
        truth = client.get("/truth").json()
        assert truth["faults"][0]["kind"] == "bearing_impact"
        assert client.post("/control", json={"action": "pause"}).json()["running"] is False


def test_stream_frame_does_not_contain_ground_truth():
    with TestClient(simulator_app) as client:
        client.post("/control", json={"action": "reset"})
        client.post("/scenario", json={"name": "bearing impact"})
        with client.websocket_connect("/stream") as socket:
            socket.send_text("subscribe")
            frame = socket.receive_json()
        client.post("/control", json={"action": "pause"})
    assert frame["label"] == "SIMULATED"
    assert "truth" not in frame
    assert frame["messages"]


def test_float32_base64_frame_round_trip():
    samples = np.array([0.25, -1.5, 9.0], dtype="<f4")
    frame = base64.b64encode(samples.tobytes()).decode("ascii")
    decoded = np.frombuffer(base64.b64decode(frame), dtype="<f4")
    np.testing.assert_array_equal(decoded, samples)


def test_twin_consumes_sensor_frame_and_updates_status():
    from src.gui.simulator_app.main import _frame
    simulator_state.t = 0
    simulator_state.faults.clear()
    frame = _frame()
    asyncio.run(_consume(frame))
    assert twin_state.received >= len(frame["messages"])
    assert twin_state.latest["sample"]["label"] == "SIMULATED"
    with TestClient(twin_app) as client:
        assert client.get("/status").status_code == 200
        assert client.get("/export/events.csv").status_code == 200


def test_overlay_off_never_fetches_truth(monkeypatch):
    calls = []
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: calls.append(a))
    twin_state.overlay = False
    asyncio.run(_read_truth())
    assert calls == []


def test_conveyor_twin_detects_and_names_belt_slip_without_truth():
    simulator = ConveyorSimulator([ConveyorEvent("belt_slip", 40, 50, .4)], seed=55)
    twin = ConveyorTwin(); states=[]
    for frame in simulator.stream(100):
        message = {key: value for key, value in frame.items()
                   if key not in {"fault_truth", "severity", "label"}}
        states.append(twin.ingest(message))
    detected = [row for row in states if row["state"] == "progressive_degradation"]
    assert detected
    assert any(row["candidate_cause"] == "belt_slip" for row in detected)
