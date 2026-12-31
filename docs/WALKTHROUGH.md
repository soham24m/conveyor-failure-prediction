# GUI walkthrough

## Bearing impact, then gear chip

1. In the project root run `python scripts/run_gui.py`.
2. Open `http://127.0.0.1:8001` and `http://127.0.0.1:8002`.
3. On the simulator, select **bearing impact then gear chip** and click **Load scenario**.
4. The simulator starts the run and draws the injected intervals in its ground-truth schematic. `POST /scenario` and `/truth` in `src/gui/simulator_app/main.py` produce this panel.
5. The simulator’s scope and spectrum show the accelerometer waveform from `src/twin/stream.py`; signal updates are sent by `/stream`.
6. On the monitor, the connection bar shows message counts, data gaps, bandwidth and per-sensor completeness. `src/gui/twin_app/main.py` validates and routes messages.
7. The bearing and gearbox panels show each twin’s estimated state and evidence from `src/twin/twin.py` and `src/gearbox/twin.py`.
8. The machine overview combines those estimates through `src/components/machine.py`; root cause is explicitly marked **CANDIDATE**.
9. The event table lists monitor-estimated transitions. Download it with the CSV link.
10. To inspect ground truth on the monitor, turn on **Evaluation overlay**. It is off by default and is not fed into any twin.

## Motor cooling loss

1. Leave both localhost apps running and press **Reset** on both if you want a fresh baseline.
2. In the simulator choose **motor cooling loss** and click **Load scenario**.
3. Watch the motor current, temperature and speed values in the simulator table and scalar trend.
4. The monitor’s motor panel compares temperature to the fitted first-order model in `src/motor/thermal.py`; `src/motor/twin.py` calculates residual, CUSUM and state.
5. The machine overview updates its throughput estimate and candidate cause chain from `src/components/machine.py`.
6. Recommendation text comes from `src/components/decision.py` and is labelled a rule-based demo.

All walkthrough scenarios in this branch use **SIMULATED** signals. Coupling and
thermal values are **ASSUMED** and are not a calibrated production-line model.
