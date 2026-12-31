"""Digital twin service: consume simulator telemetry without reading its truth.

Inputs are SensorMessage-shaped frames from the simulator WebSocket; outputs are
component and machine estimates to the monitor WebSocket and JSON routes. Ground
truth is fetched only when the evaluation overlay is explicitly enabled.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import numpy as np
import websockets
import yaml
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from src.components.machine import MachineTwin
from src.components.decision import recommend
from src.conveyor.twin import ConveyorTwin
from src.gearbox.twin import GearTwin
from src.motor.thermal import ThermalModel
from src.motor.twin import MotorTwin
from src.rca.diagnose import diagnose_conveyor
from src.registry.registry import Registry
from src.sensing.schema import SensorMessage, validate
from src.twin.twin import BearingTwin

ROOT = Path(__file__).resolve().parents[3]
STATIC = Path(__file__).resolve().parent / "static"
DEFAULT_SOURCE = os.environ.get("TWIN_SOURCE", "ws://127.0.0.1:8001/stream")
SAMPLE_COUNT = 20480
UI_HISTORY_MAX = 600
EVENT_LIMIT = 10000
SENSOR_CONFIG = yaml.safe_load((ROOT / "config/sensors.yaml").read_text(encoding="utf-8"))["sensors"]
SENSOR_CATALOGUE = {row["sensor_id"]: row for row in SENSOR_CONFIG}
EXPECTED_SENSOR_IDS = ("acc_driven", "temp_motor", "current", "tach", "load", "belt_speed",
                       "tail_speed", "belt_scale", "temp_idler")


class MonitorState:
    """Latest estimates and monitor-only event history."""
    def __init__(self):
        self.source = DEFAULT_SOURCE
        self.running = True
        self.overlay = False
        self.received = 0
        self.lost = 0
        self.last_receive = None
        self.previous_t = None
        self.latest: dict[str, Any] = {"label": "SIMULATED", "connected": False, "components": {}}
        self.events: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self.clients: set[WebSocket] = set()
        self.truth: list[dict] = []
        self.last_truth_fetch = 0.0
        self.last_state: dict[str, str] = {}
        self.sensor_counts: dict[str, int] = {}
        self.sensor_flags: dict[str, set[str]] = {}
        self.sensor_last_value: dict[str, float] = {}
        self.sensor_repeat_count: dict[str, int] = {}
        self.bearing = BearingTwin()
        self.gearbox = GearTwin()
        self.motor = MotorTwin(ThermalModel(alpha=0.00035, beta=0.005))
        self.conveyor = ConveyorTwin()
        self.machine = MachineTwin([self.motor, self.gearbox, self.bearing, self.conveyor])
        self.registry = Registry(ROOT / "results/gui/twin_registry.sqlite")
        self.registry.register("motor", "motor", sensor_ids=["current", "tach", "temp_motor"])
        self.registry.register("gearbox", "gearbox", sensor_ids=["acc_gb_housing"])
        self.registry.register("bearing", "bearing", sensor_ids=["acc_driven", "temp_driven"])
        self.registry.register("conveyor", "conveyor", sensor_ids=["belt_speed", "belt_scale", "acc_idler", "temp_idler"])

    def reset(self):
        self.__init__()


STATE = MonitorState()
app = FastAPI(title="Digital Twin Monitor", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/assets", StaticFiles(directory=ROOT / "src" / "gui" / "static"), name="assets")


async def _broadcast(value: dict):
    dead = []
    for ws in tuple(STATE.clients):
        try: await ws.send_json(value)
        except Exception: dead.append(ws)
    for ws in dead: STATE.clients.discard(ws)


async def _consume(frame: dict):
    now = time.monotonic()
    t = float(frame["t"])
    if STATE.previous_t is not None and t > STATE.previous_t + 1:
        STATE.lost += int(t - STATE.previous_t - 1)
    STATE.previous_t = t; STATE.received += len(frame.get("messages", [])); STATE.last_receive = now
    vib = next((m for m in frame["messages"] if m["sensor_id"] == "acc_driven"), None)
    values = {m["sensor_id"]: m.get("values", [None])[0] for m in frame.get("messages", []) if "values" in m}
    message_map = {m["sensor_id"]: m for m in frame.get("messages", [])}
    for sid, raw_message in message_map.items():
        spec = SENSOR_CATALOGUE.get(sid)
        if not spec: continue
        if "payload_b64" in raw_message:
            import base64
            sensor_samples = np.frombuffer(base64.b64decode(raw_message["payload_b64"]), dtype="<f4").astype(float)
        else:
            sensor_samples = np.asarray(raw_message.get("values", []), dtype=float)
        sensor_message = SensorMessage(int(raw_message.get("version", 1)), sid, str(raw_message.get("component_id", spec["component_id"])),
                                       float(raw_message.get("t_start", t)), float(spec["fs"]), str(spec["unit"]),
                                       sensor_samples, list(raw_message.get("quality_flags", [])))
        issues = validate(sensor_message, SENSOR_CATALOGUE)
        STATE.sensor_counts[sid] = STATE.sensor_counts.get(sid, 0) + 1
        flags = set(issues) | set(raw_message.get("quality_flags", []))
        if sensor_samples.size:
            value = float(sensor_samples[-1])
            if sid in STATE.sensor_last_value and value == STATE.sensor_last_value[sid]:
                STATE.sensor_repeat_count[sid] = STATE.sensor_repeat_count.get(sid, 0) + 1
            else:
                STATE.sensor_repeat_count[sid] = 0
            STATE.sensor_last_value[sid] = value
            if STATE.sensor_repeat_count[sid] >= 5: flags.add("stale_data")
        STATE.sensor_flags[sid] = flags
    component_messages: dict[str, dict] = {
        "motor": {"t": t, "current": values.get("current"), "temperature": values.get("temp_motor"),
                  "speed": values.get("tach"), "coolant": 25.0, "load": frame.get("load", 1.0),
                  "label": frame.get("label", "SIMULATED")}}
    if vib:
        import base64
        raw = np.frombuffer(base64.b64decode(vib["payload_b64"]), dtype="<f4").astype(float)
        if raw.shape != (SAMPLE_COUNT,): raise ValueError("invalid float32 waveform frame")
        component_messages["driven_bearing"] = {"t": t, "rpm": float(frame["rpm"]), "load": float(frame["load"]), "samples": raw}
        component_messages["gearbox"] = {"t": t, "rpm": float(frame["rpm"]), "samples": raw}
    elif frame.get("feature_messages"):
        fm = frame["feature_messages"]
        component_messages["driven_bearing"] = {"t": t, "rpm": float(frame["rpm"]),
                                                  "feature_values": fm["bearing"]["values"]}
        component_messages["gearbox"] = {"t": t, "rpm": float(frame["rpm"]),
                                          "feature_values": fm["gearbox"]}
    conveyor_fields = frame.get("conveyor")
    if conveyor_fields:
        component_messages["conveyor"] = {"t": t, **conveyor_fields, "label": frame.get("label", "SIMULATED")}
    machine = STATE.machine.ingest(component_messages)
    bearing = STATE.bearing.current_condition()
    gear = STATE.gearbox.current_condition()
    motor = STATE.motor.current_condition()
    conveyor = STATE.conveyor.current_condition()
    components = {"bearing": bearing, "gearbox": gear, "motor": motor}
    if conveyor_fields: components["conveyor"] = conveyor
    for name, component in components.items():
        state = component.get("state", "healthy")
        old = STATE.last_state.get(name, "healthy")
        if state != old:
            event = {"time": t, "component": name, "from_state": old, "to_state": state,
                     "reason": component.get("reason", ""), "label": frame.get("label", "SIMULATED")}
            STATE.events.append(event); STATE.events[:] = STATE.events[-EVENT_LIMIT:]
            STATE.last_state[name] = state
            registry_name = "bearing" if name == "bearing" else name
            if registry_name in STATE.registry.components:
                STATE.registry.update_state(registry_name, t, state, component.get("health_index"),
                                            component.get("reason", ""), frame.get("label", "SIMULATED"))
    sample = {"time": t, "vibration_rms": float(frame.get("features", {}).get("vibration_rms", 0)),
              "current": values.get("current", 0), "speed": values.get("tach", 0),
              "temperature": values.get("temp_motor", 0),
              "components": {name: {"state": val.get("state"), "health_index": val.get("health_index"),
                                    "reason": val.get("reason"), "residual": val.get("residual"),
                                    "cusum": val.get("cusum", getattr(STATE.gearbox if name == "gearbox" else STATE.bearing, "cusum", 0))}
                             for name, val in components.items()},
              "machine": machine, "bandwidth_bytes": int(frame.get("bandwidth_bytes", 0)), "label": frame.get("label", "SIMULATED")}
    STATE.history.append(sample); STATE.history[:] = STATE.history[-UI_HISTORY_MAX:]
    recommendation = {name: recommend(name, value) for name, value in components.items()}
    rca = diagnose_conveyor(conveyor) if conveyor_fields else {"likely_cause": "inconclusive", "ranked": [], "label": "inconclusive"}
    completeness = {sid: STATE.sensor_counts.get(sid, 0) / max(1, int(t) + 1) for sid in EXPECTED_SENSOR_IDS}
    quality = {sid: {"completeness": completeness[sid], "flags": sorted(STATE.sensor_flags.get(sid, set()))}
               for sid in EXPECTED_SENSOR_IDS}
    STATE.latest = {"connected": True, "source": STATE.source, "received": STATE.received, "lost": STATE.lost,
                    "latency_ms": max(0.0, (time.monotonic() - now) * 1000), "sample": sample,
                    "components": components, "machine": machine, "evaluation_overlay": STATE.overlay,
                    "recommendations": recommendation, "rca": rca, "sensor_quality": quality,
                    "truth": STATE.truth if STATE.overlay else [], "label": frame.get("label", "SIMULATED")}
    await _broadcast({"type": "update", "data": STATE.latest, "history": STATE.history[-180:]})


async def _source_loop():
    while STATE.running:
        active_source = STATE.source
        try:
            async with websockets.connect(active_source, max_size=8_000_000, ping_interval=20) as socket:
                STATE.latest = {**STATE.latest, "connected": True, "source": active_source}
                while STATE.running:
                    if active_source != STATE.source:
                        break
                    try:
                        raw = await asyncio.wait_for(socket.recv(), timeout=1.0)
                    except asyncio.TimeoutError:
                        if STATE.last_receive is not None and time.monotonic() - STATE.last_receive > 3.0:
                            STATE.latest = {**STATE.latest, "connected": False, "data_gap": True,
                                            "error": "No recent simulator telemetry; component state is stale."}
                            await _broadcast({"type": "update", "data": STATE.latest, "history": STATE.history[-180:]})
                        continue
                    await _consume(json.loads(raw))
                    if STATE.overlay:
                        await _read_truth()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            STATE.latest = {**STATE.latest, "connected": False, "source": STATE.source,
                            "error": str(exc), "data_gap": True}
            for name in ("bearing", "gearbox", "motor"):
                component = getattr(STATE, name)
                component.latest = {**component.current_condition(), "state": "data_gap",
                                    "reason": "Source disconnected; telemetry is stale."}
            await _broadcast({"type": "update", "data": STATE.latest, "history": STATE.history[-180:]})
            await asyncio.sleep(1)


async def _read_truth():
    """Read simulator truth only after the user opts into evaluation overlay."""
    if not STATE.overlay: return
    now = time.monotonic()
    if now - STATE.last_truth_fetch < 1.0: return
    STATE.last_truth_fetch = now
    import urllib.request
    parsed = urlparse(STATE.source)
    http_url = f"http://{parsed.hostname}:{parsed.port or 80}/truth"
    try:
        with urllib.request.urlopen(http_url, timeout=0.5) as response:
            STATE.truth = json.loads(response.read()).get("faults", [])
    except Exception:
        STATE.truth = []


@app.on_event("startup")
async def startup():
    app.state.source_task = asyncio.create_task(_source_loop())


@app.on_event("shutdown")
async def shutdown():
    task = getattr(app.state, "source_task", None)
    if task: task.cancel()


@app.get("/", response_class=HTMLResponse)
async def home(): return FileResponse(STATIC / "twin.html")


@app.get("/status")
async def status():
    return {"source": STATE.source, "connected": STATE.latest.get("connected", False),
            "received": STATE.received, "lost": STATE.lost, "overlay": STATE.overlay,
            "latest": STATE.latest, "history": STATE.history[-UI_HISTORY_MAX:], "label": "SIMULATED"}


@app.get("/events")
async def events(): return {"events": list(reversed(STATE.events)), "label": "component estimates"}


@app.get("/sources")
async def sources():
    ims_path = ROOT / "data" / "ims" / "2nd_test"
    gear_path = ROOT / "data" / "gearbox" / "metadata.csv"
    ims_files = ims_path.is_dir() and any(path.is_file() for path in ims_path.iterdir())
    return {"sources": [
        {"name": "SIMULATED simulator WebSocket", "available": True, "url": DEFAULT_SOURCE, "label": "SIMULATED"},
        {"name": "IMS 2nd_test replay", "available": bool(ims_files), "label": "REAL",
         "message": "Replay integration is not yet connected." if ims_files else
         "Disabled: data/ims/2nd_test is absent in this checkout."},
        {"name": "Gearbox replay", "available": gear_path.is_file(), "label": "REAL",
         "message": "Requires raw files plus a verified metadata.csv manifest."},
    ]}


@app.get("/export/events.csv")
async def export_events():
    output = io.StringIO(); columns = ["time", "component", "from_state", "to_state", "reason", "label"]
    writer = csv.DictWriter(output, fieldnames=columns); writer.writeheader(); writer.writerows(STATE.events)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=events.csv"})


@app.post("/source")
async def source(body: dict):
    url = str(body.get("url", DEFAULT_SOURCE))
    if not url.startswith("ws://127.0.0.1:") and not url.startswith("ws://localhost:"):
        return {"ok": False, "error": "Only a local WebSocket source is allowed."}
    STATE.source = url
    if "overlay" in body: STATE.overlay = bool(body["overlay"])
    return {"ok": True, "source": STATE.source, "overlay": STATE.overlay}


@app.post("/reset")
async def reset():
    STATE.reset()
    return {"ok": True}


@app.websocket("/live")
async def live(ws: WebSocket):
    await ws.accept(); STATE.clients.add(ws)
    try:
        await ws.send_json({"type": "update", "data": STATE.latest, "history": STATE.history[-180:]})
        while True: await ws.receive_text()
    except WebSocketDisconnect: STATE.clients.discard(ws)

