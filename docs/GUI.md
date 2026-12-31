# Local GUI applications

## Start

```bash
python scripts/run_gui.py
```

This starts two independent localhost processes: the Physical AI Simulator at
`http://127.0.0.1:8001` and the Digital Twin Monitor at
`http://127.0.0.1:8002`. Both use FastAPI/Uvicorn, a local WebSocket, static
HTML, vanilla JavaScript, and Plotly.js bundled at
`src/gui/static/plotly.min.js`; the pages make no CDN calls.

## Separation and message flow

The simulator creates SensorMessage-shaped records. A raw accelerometer window
is encoded as base64 little-endian float32; scalar telemetry uses one value per
sensor and machine second. In `features` mode the simulator calls the shared
bearing and gearbox feature functions at the edge and sends FeatureMessage
fields. The monitor receives `/stream`, then calls BearingTwin, GearTwin,
MotorTwin, ConveyorTwin, Registry, MachineTwin, the decision rule, and conveyor
RCA. Ground truth is not present in the stream. The monitor only requests
`/truth` while its evaluation overlay is explicitly enabled.

## Main routes

| App | Route | Purpose |
|---|---|---|
| Simulator | `GET /state` | Latest simulator controls and telemetry |
| Simulator | `WS /stream` | Sensor frames; no truth fields |
| Simulator | `POST /control` | Run, pause, reset, operating point, scale, data mode |
| Simulator | `POST /faults`, `POST /scenario` | Inject a fault or load a preset |
| Simulator | `GET /truth` | Ground-truth intervals for its UI or opted-in evaluation |
| Simulator | `POST /record`, `POST /replay` | Save and replay local JSONL sessions |
| Twin | `WS /live`, `GET /status` | Current estimates and UI updates |
| Twin | `GET /events`, `GET /export/events.csv` | Event list and download |
| Twin | `POST /source`, `POST /reset` | Change local source / reset the estimates |

The `--source` option on `scripts/run_twin_app.py` and `scripts/run_gui.py`
selects a local WebSocket URL. Raw waveform mode uses more bandwidth than
feature mode; the simulator UI reports payload bytes. At 20x and 60x, feature
mode is recommended because the CPU-bound Python twin may not keep up with all
20 kHz transforms.

## Labels and assumptions

All GUI generated signals and fault scenarios are **SIMULATED**. The dependency
graph and conveyor physics are **ASSUMED**, teaching-level values. The current
branch does not connect the IMS replay source to the UI. There is no user
authentication because the apps bind to localhost by default.
