# Code map

```text
sensor models / physical simulator
              ↓ SensorMessage / FeatureMessage
stream + quality validation
              ↓
bearing twin ─ gearbox twin ─ motor twin ─ conveyor twin
                         ↓
                 Registry + MachineTwin
                         ↓
                 RCA + decision rules
                         ↓
                Digital Twin Monitor
```

| File | Plain-language job | Input | Output | GUI panel |
|---|---|---|---|---|
| `src/gui/simulator_app/main.py` | Runs controls and makes the simulated sensor stream | HTTP control, fault and scenario requests | Sensor frames and separate truth intervals | Simulator controls, truth schematic, stream |
| `src/twin/stream.py` | Makes the assumed bearing vibration waveform | Time, speed, load, fault events | 20 kHz float32 windows | Simulator scope and spectrum |
| `src/sensing/schema.py` | Defines and checks sensor message shape and quality | `SensorMessage`, catalogue | Quality issue list | Twin data-quality bar |
| `src/common.py` | Calculates shared bearing vibration features | Waveform, sample rate, fault frequency | Six bearing features | Twin bearing panel |
| `src/gearbox/features.py` | Calculates gear mesh and sideband indicators | Waveform, shaft speed | GMF, sideband, FM4, SLF | Gearbox panel |
| `src/twin/twin.py` | Estimates bearing health using residual and CUSUM | Bearing message | State, residual, health index | Bearing panel |
| `src/gearbox/twin.py` | Estimates gear health from mesh and sideband ratios | Gearbox message | State and feature ratios | Gearbox panel |
| `src/motor/thermal.py` | Fits and steps the small motor temperature model | Current and coolant/temperature profile | Predicted temperature | Motor panel |
| `src/motor/twin.py` | Compares observed motor temperature to the model | Current, speed, temperature | Residual, CUSUM, state | Motor panel |
| `src/conveyor/simulator.py` | Generates belt and idler telemetry with fault presets | Time, event, severity | Belt, throughput, vibration and temperature values | Simulator conveyor and sensors |
| `src/conveyor/twin.py` | Estimates conveyor health and candidate fault | Conveyor feature frame | State, evidence, candidate cause | Conveyor panel |
| `src/registry/registry.py` | Stores component states and transitions | State changes | SQLite history and event records | Twin event log |
| `src/components/machine.py` | Combines components using configured couplings | Component estimates | Machine state, throughput, candidate chain | Machine overview |
| `src/rca/diagnose.py` | Ranks bearing and conveyor causes from evidence | Features and references | Ranked candidate causes | Root cause panel |
| `src/components/decision.py` | Applies transparent monitor/inspect/stop rules | State and health index | Recommendation plus rule | Component evidence |
| `src/gui/twin_app/main.py` | Connects to telemetry and runs the shared twin modules | WebSocket sensor frames | Estimates, quality and events | All monitor panels |

## Read the code in this order

1. `src/sensing/schema.py`
2. `src/twin/stream.py`
3. `src/gui/simulator_app/main.py`
4. `src/twin/twin.py`
5. `src/gearbox/twin.py`
6. `src/motor/thermal.py`
7. `src/motor/twin.py`
8. `src/conveyor/simulator.py`
9. `src/conveyor/twin.py`
10. `src/components/machine.py`
