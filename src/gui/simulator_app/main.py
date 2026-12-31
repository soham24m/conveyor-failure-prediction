"""Physical simulator service: generate SIMULATED sensor frames and ground truth.

Inputs are local control/fault requests. Outputs are SensorMessage-shaped JSON
frames with float32 samples encoded as base64 and a truth endpoint used only by
the simulator UI or the opt-in evaluation overlay. Run with
``python scripts/run_simulator_app.py``.
"""
from __future__ import annotations

import asyncio
import base64
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.twin.stream import MachineSimulator, SAMPLE_RATE_HZ, SAMPLES_PER_MESSAGE
from src.conveyor.simulator import ConveyorEvent, ConveyorSimulator

ROOT = Path(__file__).resolve().parents[3]
STATIC = Path(__file__).resolve().parent / "static"
DEFAULT_RPM = 2000.0
DEFAULT_LOAD = 1.0
DEFAULT_NOISE = 0.20
DEFAULT_TIME_SCALE = 1.0
MAX_TIME_SCALE = 60.0
MIN_TIME_SCALE = 1.0
SENSOR_RATE_HZ = 1.0
SESSIONS_DIR = ROOT / "data" / "sessions"


class SimulatorState:
    """Mutable state shared by the simulator routes and stream task."""
    def __init__(self):
        self.running = False
        self.t = 0
        self.rpm = DEFAULT_RPM
        self.load = DEFAULT_LOAD
        self.noise = DEFAULT_NOISE
        self.dropout = 0.0
        self.jitter = 0.0
        self.scale = DEFAULT_TIME_SCALE
        self.mode = "raw"
        self.faults: list[dict[str, Any]] = []
        self.scenario = "healthy"
        self.latest: dict[str, Any] = {}
        self.clients: set[WebSocket] = set()
        self.recorder: Any = None
        self.replay_file: str | None = None
        self.replay_handle: Any = None
        self.started_at = time.monotonic()
        self.rng = np.random.default_rng(1515)

    def truth(self):
        return [{**fault, "end_s": fault["start_s"] + fault["duration_s"], "label": "SIMULATED"}
                for fault in self.faults]


STATE = SimulatorState()
app = FastAPI(title="Physical AI Simulator", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/assets", StaticFiles(directory=ROOT / "src" / "gui" / "static"), name="assets")


def _fault_active(kind: str, t: float) -> dict | None:
    return next((fault for fault in STATE.faults
                 if fault["kind"] == kind and fault["start_s"] <= t < fault["start_s"] + fault["duration_s"]), None)


def _frame() -> dict[str, Any] | None:
    """Build one sensor tick from the shared machine signal generator."""
    t = STATE.t
    if STATE.rng.random() < STATE.dropout:
        STATE.t += 1
        return None
    sim = MachineSimulator(1, seed=2026 + t, dropout_probability=0.0, base_rpm=STATE.rpm,
                           base_load=STATE.load, noise_std=max(0.0, STATE.noise))
    msg = next(sim.stream())
    x = np.asarray(msg["samples"], dtype=np.float32)
    active = [f for f in STATE.faults if f["start_s"] <= t < f["start_s"] + f["duration_s"]]
    for fault in active:
        severity = float(fault["severity"])
        kind = fault["kind"]
        if kind in {"bearing_impact", "impact", "idler_seizure", "belt_damage"}:
            x += (severity * 1.5 * np.exp(-np.arange(len(x), dtype=np.float32) / 500)
                  * (np.arange(len(x)) % 4096 < 32)).astype(np.float32)
        elif kind in {"lubrication_loss", "gear_chip", "belt_slip", "mistracking"}:
            phase = np.arange(len(x), dtype=np.float32) / len(x) * 2 * np.pi
            x *= 1 + severity * 0.5 * np.sin(phase * 12)
        elif kind in {"overload", "material_jam"}:
            x *= 1 + severity * 0.5
    if STATE.noise != DEFAULT_NOISE:
        x += STATE.rng.normal(0, max(0.0, STATE.noise - DEFAULT_NOISE), len(x)).astype(np.float32)
    current = max(0.0, 8.0 * STATE.load + sum(f["severity"] * 2 for f in active if f["kind"] in {"overload", "material_jam"}))
    speed = STATE.rpm * (0.94 if any(f["kind"] in {"belt_slip", "material_jam"} for f in active) else 1.0)
    temperature = 28.0 + 0.012 * t + sum(f["severity"] * 3 for f in active if f["kind"] in {"motor_cooling_loss", "idler_seizure"})
    vibration_b64 = base64.b64encode(x.tobytes()).decode("ascii")
    machine_t = t + (float(STATE.rng.uniform(-STATE.jitter, STATE.jitter)) if STATE.jitter else 0.0)
    vibration_message = {"version": 1, "sensor_id": "acc_driven", "component_id": "driven_bearing",
                         "t_start": machine_t, "fs": SAMPLE_RATE_HZ, "unit": "m/s^2",
                         "sample_format": "float32-le", "sample_count": SAMPLES_PER_MESSAGE,
                         "payload_b64": vibration_b64, "quality_flags": [], "rpm": STATE.rpm, "load": STATE.load}
    conveyor_faults = [ConveyorEvent(kind=f["kind"], start_s=0.0, duration_s=1.0, severity=float(f["severity"]))
                       for f in active if f["component"] == "conveyor"]
    conveyor_frame = next(ConveyorSimulator(conveyor_faults, seed=4000 + t).stream(1, include_waveform=(STATE.mode == "raw")))
    conveyor_fields = {k: conveyor_frame[k] for k in ("drive_speed_rad_s", "belt_speed_m_s", "tail_speed_m_s",
                      "slip_ratio", "current_a", "idler_rms", "envelope_energy_ratio",
                      "belt_revolution_periodicity", "throughput_kg_s", "idler_temperature_c", "load_kg_m")}
    scalars = [{"version": 1, "sensor_id": sid, "component_id": component, "t_start": machine_t,
                "feature_names": [sid], "values": [float(value)], "window_s": 1.0,
                "fs": SENSOR_RATE_HZ, "unit": unit, "quality_flags": [], "rpm": STATE.rpm, "load": STATE.load}
               for sid, component, unit, value in (("temp_motor", "motor", "degC", temperature),
                                                   ("current", "motor", "A", current),
                                                   ("tach", "motor", "rpm", speed),
                                                   ("load", "driven_shaft", "Nm", 100 * STATE.load),
                                                   ("belt_speed", "conveyor", "m/s", conveyor_frame["belt_speed_m_s"]),
                                                   ("tail_speed", "conveyor", "rpm", conveyor_frame["tail_speed_m_s"] * 60),
                                                   ("belt_scale", "conveyor", "kg/s", conveyor_frame["throughput_kg_s"]),
                                                   ("temp_idler", "conveyor", "degC", conveyor_frame["idler_temperature_c"]))]
    feature_messages = None
    if STATE.mode == "features":
        from src.common import features as bearing_features
        from src.gearbox.features import gear_features
        feature_messages = {
            "bearing": {"version": 1, "sensor_id": "acc_driven_features", "component_id": "driven_bearing",
                        "t_start": float(t), "feature_names": ["rms", "peak", "kurtosis", "crest_factor", "skewness", "envelope_energy"],
                        "values": bearing_features(x, SAMPLE_RATE_HZ, 3.58 * STATE.rpm / 60).tolist(),
                        "window_s": 1.0, "unit": "features", "fs": 1.0, "quality_flags": [], "rpm": STATE.rpm, "load": STATE.load},
            "gearbox": gear_features(x, STATE.rpm),
        }
        messages = scalars
    else:
        messages = [vibration_message, *scalars]
        if "idler_waveform" in conveyor_frame:
            idler_b64 = base64.b64encode(conveyor_frame["idler_waveform"].tobytes()).decode("ascii")
            messages.append({"version": 1, "sensor_id": "acc_idler", "component_id": "conveyor",
                             "t_start": machine_t, "fs": conveyor_frame["idler_sample_rate_hz"],
                             "unit": "m/s^2", "sample_format": "float32-le",
                             "sample_count": len(conveyor_frame["idler_waveform"]),
                             "payload_b64": idler_b64, "quality_flags": []})
    for fault in active:
        if fault["kind"] != "sensor_dropout":
            continue
        if fault["component"] in {"driven_bearing", "gearbox"}:
            messages = [message for message in messages if message["sensor_id"] != "acc_driven"]
            if feature_messages: feature_messages = None
        elif fault["component"] == "motor":
            messages = [message for message in messages if message["sensor_id"] not in {"current", "temp_motor", "tach"}]
        elif fault["component"] == "conveyor":
            messages = [message for message in messages if message["sensor_id"] not in {"belt_speed", "tail_speed", "belt_scale", "temp_idler", "acc_idler"}]
            conveyor_fields = {}
    frame = {"t": machine_t, "rpm": float(STATE.rpm), "load": float(STATE.load), "mode": STATE.mode,
             "label": "SIMULATED", "messages": messages, "feature_messages": feature_messages,
             "conveyor": conveyor_fields,
             "features": {"vibration_rms": float(np.sqrt(np.mean(x.astype(float) ** 2))),
                          "current": current, "speed": speed, "temperature": temperature},
             "bandwidth_bytes": (len(vibration_b64) + (len(idler_b64) if STATE.mode == "raw" and "idler_waveform" in conveyor_frame else 0))
             if STATE.mode == "raw" else 256}
    STATE.t += 1
    return frame


async def _broadcast(frame: dict[str, Any]):
    STATE.latest = frame
    if STATE.recorder:
        STATE.recorder.write(json.dumps({k: v for k, v in frame.items() if k != "truth"}) + "\n")
        STATE.recorder.flush()
    dead = []
    for client in tuple(STATE.clients):
        try:
            await client.send_json(frame)
        except Exception:
            dead.append(client)
    for client in dead:
        STATE.clients.discard(client)


@app.on_event("startup")
async def startup():
    async def loop():
        while True:
            if STATE.running:
                if STATE.replay_file:
                    if STATE.replay_handle is None:
                        STATE.replay_handle = open(STATE.replay_file, encoding="utf-8")
                    line = STATE.replay_handle.readline()
                    if not line:
                        STATE.replay_handle.seek(0)
                        line = STATE.replay_handle.readline()
                    if line:
                        await _broadcast(json.loads(line))
                    await asyncio.sleep(max(0.01, 1.0 / max(MIN_TIME_SCALE, STATE.scale)))
                    continue
                frame = _frame()
                if frame is not None:
                    await _broadcast(frame)
                await asyncio.sleep(max(0.01, 1.0 / max(MIN_TIME_SCALE, STATE.scale)))
            else:
                await asyncio.sleep(0.1)
    app.state.simulator_task = asyncio.create_task(loop())


@app.on_event("shutdown")
async def shutdown():
    task = getattr(app.state, "simulator_task", None)
    if task:
        task.cancel()
    if STATE.recorder:
        STATE.recorder.close(); STATE.recorder = None


@app.get("/", response_class=HTMLResponse)
async def home():
    return FileResponse(STATIC / "simulator.html")


@app.get("/state")
async def state():
    return {"running": STATE.running, "time_s": STATE.t, "rpm": STATE.rpm, "load": STATE.load,
            "noise": STATE.noise, "dropout": STATE.dropout, "jitter": STATE.jitter,
            "time_scale": STATE.scale, "mode": STATE.mode, "latest": STATE.latest,
            "label": "SIMULATED"}


@app.post("/control")
async def control(body: dict):
    if "action" in body:
        action = body["action"]
        if action == "run": STATE.running = True
        elif action == "pause": STATE.running = False
        elif action == "reset":
            STATE.running = False; STATE.t = 0; STATE.faults.clear(); STATE.latest = {}; STATE.scenario = "healthy"
            STATE.replay_file = None
            if STATE.replay_handle: STATE.replay_handle.close(); STATE.replay_handle = None
        else: return {"ok": False, "error": "action must be run, pause, or reset"}
    for name, low, high in (("rpm", 100, 6000), ("load", 0.0, 5.0), ("noise", 0.0, 5.0),
                            ("dropout", 0.0, 0.99), ("jitter", 0.0, 0.95),
                            ("time_scale", MIN_TIME_SCALE, MAX_TIME_SCALE)):
        if name in body:
            value = float(body[name])
            if not low <= value <= high: return {"ok": False, "error": f"{name} outside allowed range"}
            setattr(STATE, "scale" if name == "time_scale" else name, value)
    if "mode" in body:
        if body["mode"] not in {"raw", "features"}: return {"ok": False, "error": "mode must be raw or features"}
        STATE.mode = body["mode"]
    return {"ok": True, "running": STATE.running, "time_s": STATE.t}


@app.post("/faults")
async def faults(body: dict):
    kind = str(body.get("kind", "bearing_impact"))
    component = str(body.get("component", "driven_bearing"))
    duration = float(body.get("duration", 60)); severity = float(body.get("severity", 0.7))
    start = float(body.get("start_offset", 0)) + STATE.t
    if duration <= 0 or not 0 <= severity <= 1: return {"ok": False, "error": "duration > 0 and severity in [0,1] required"}
    fault = {"component": component, "kind": kind, "start_s": start, "duration_s": duration, "severity": severity}
    STATE.faults.append(fault)
    return {"ok": True, "fault": fault, "label": "SIMULATED"}


SCENARIOS = {
    "healthy": [], "bearing impact": [{"component": "driven_bearing", "kind": "bearing_impact", "start_offset": 5, "duration": 30, "severity": 0.8}],
    "bearing impact then gear chip": [{"component": "driven_bearing", "kind": "bearing_impact", "start_offset": 5, "duration": 30, "severity": 0.8}, {"component": "gearbox", "kind": "gear_chip", "start_offset": 40, "duration": 120, "severity": 0.7}],
    "lubrication loss": [{"component": "driven_bearing", "kind": "lubrication_loss", "start_offset": 5, "duration": 120, "severity": 0.6}],
    "gear chip": [{"component": "gearbox", "kind": "gear_chip", "start_offset": 5, "duration": 120, "severity": 0.7}],
    "motor cooling loss": [{"component": "motor", "kind": "motor_cooling_loss", "start_offset": 5, "duration": 120, "severity": 0.7}],
    "overload": [{"component": "motor", "kind": "overload", "start_offset": 5, "duration": 30, "severity": 0.8}],
    "two overlapping faults": [{"component": "motor", "kind": "motor_cooling_loss", "start_offset": 5, "duration": 120, "severity": 0.7}, {"component": "gearbox", "kind": "gear_chip", "start_offset": 7, "duration": 120, "severity": 0.7}],
    "sensor dropout burst": [{"component": "driven_bearing", "kind": "sensor_dropout", "start_offset": 5, "duration": 20, "severity": 1.0}],
    "belt slip": [{"component": "conveyor", "kind": "belt_slip", "start_offset": 5, "duration": 90, "severity": 0.7}],
    "belt damage": [{"component": "conveyor", "kind": "belt_damage", "start_offset": 5, "duration": 90, "severity": 0.7}],
    "idler seizure": [{"component": "conveyor", "kind": "idler_seizure", "start_offset": 5, "duration": 90, "severity": 0.7}],
    "material jam": [{"component": "conveyor", "kind": "material_jam", "start_offset": 5, "duration": 30, "severity": 0.7}],
    "mistracking": [{"component": "conveyor", "kind": "mistracking", "start_offset": 5, "duration": 90, "severity": 0.7}],
}


@app.post("/scenario")
async def scenario(body: dict):
    name = str(body.get("name", "healthy"))
    if name not in SCENARIOS: return {"ok": False, "error": "unknown scenario", "available": list(SCENARIOS)}
    STATE.scenario = name; STATE.faults.clear()
    for fault in SCENARIOS[name]:
        STATE.faults.append({"component": fault["component"], "kind": fault["kind"],
                             "start_s": STATE.t + fault["start_offset"],
                             "duration_s": fault["duration"], "severity": fault["severity"]})
    STATE.running = True
    return {"ok": True, "scenario": name, "truth": STATE.truth(), "label": "SIMULATED"}


@app.get("/truth")
async def truth():
    return {"label": "SIMULATED ground truth; simulator UI/evaluation only", "faults": STATE.truth()}


@app.post("/record")
async def record(body: dict):
    action = body.get("action", "start")
    if action == "stop":
        if STATE.recorder: STATE.recorder.close(); STATE.recorder = None
        return {"ok": True, "recording": False}
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    name = Path(str(body.get("name", f"session-{int(time.time())}.jsonl"))).name
    if not name.endswith(".jsonl"): name += ".jsonl"
    if STATE.recorder: STATE.recorder.close()
    STATE.recorder = open(SESSIONS_DIR / name, "w", encoding="utf-8")
    return {"ok": True, "recording": True, "file": f"data/sessions/{name}"}


@app.post("/replay")
async def replay(body: dict):
    name = Path(str(body.get("file", ""))).name
    path = SESSIONS_DIR / name
    if not path.is_file(): return {"ok": False, "error": "session not found under data/sessions"}
    STATE.replay_file = str(path)
    if STATE.replay_handle: STATE.replay_handle.close()
    STATE.replay_handle = None; STATE.running = True
    return {"ok": True, "file": name, "message": "Replaying recorded sensor frames."}


@app.websocket("/stream")
async def stream(ws: WebSocket):
    await ws.accept(); STATE.clients.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        STATE.clients.discard(ws)

