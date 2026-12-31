# Day 12 state

## Starting state

The branch started from `day11-rca-gear` at commit `1a62f71`. Day 10 had the
bearing twin, injected transient events, three severity values in the RCA
batch, and hysteresis via CUSUM plus an event-end threshold. Its previous
demo did not include a 30-minute healthy false-alarm measurement. Day 12's
compute study adds that measurement rather than describing it as old work.

Day 11 bearing RCA, simulated gearbox twin, common Component interface, and
MachineTwin wrapper were present. Day 11 outputs and prior tests were present.

## Completed in Step 0 and Day 12

- Added the assumed sensor catalogue, schema validation, simulated acquisition,
  edge feature messages, registry persistence, and registry demo.
- Added gear mesh, sideband, TSA, FM4, and sideband-level indicators.
- Added volume and compute measurements, sensor ablation, dependency propagation,
  throughput estimate, cascade demo, and report assets.
- Added tests for catalogue validation, routing, persistence, feature-fed parity,
  gearbox indicators, speed estimation, and delayed dependency activation.
- Rechecked the Day 10 twin batch at 20 seeds per fault kind and each of three
  severities. Its low-severity progressive class accuracy was only 10 percent;
  some short healthy prefixes had false alarms, even though the separate
  30-minute healthy stream measured zero for its two tested paths.

All synthetic data and assumed rig values are labelled SIMULATED. The only real
data reference remains IMS 2nd_test. Any recalled readme fact stays UNVERIFIED
and must be verified against the readme.

## Day 13 gearbox data status (2026-12-30)

- Starting branch: `day12-sensing-registry`, commit `1da8b4c`; the Day 12 checkout's uncommitted user files were left untouched in a separate worktree.
- Baseline checks: 40 tests passed; `pyflakes src scripts tests` passed before Day 13 work.
- Selected Kaggle candidate: PHM 2009 gearbox fault dataset, Kaggle card reports 394.96 MB and 110 files. Card license is Unknown. The card preview lists the input-side and output-side accelerometers plus tachometer for `Run_1.csv`.
- The Kaggle CLI is unavailable here and no authenticated session is configured. No raw data was downloaded and no Kaggle access restriction was bypassed.
- Loader, explicit metadata manifest contract, analysis runner, and real-window GearTwin replay were added. Runners skip with a plain message and write not-run artifacts when files or a verified manifest are absent.
- Real-data cold-start, supervised, load-level, ablation, and replay results: **not run: data unavailable**. Simulated-versus-real comparison has simulated ratios only; real ratios are empty.
- Dataset-specific rate, condition mapping, load levels, units, and tooth/speed facts remain unstated in the accessible Kaggle card. A metadata manifest must be transcribed from the dataset's included `readme2.docx` before any real analysis.

## Day 14 motor and machine status (2026-12-30)

- No suitable real motor time-series dataset was downloaded; the thermal fit and injected motor faults are **SIMULATED**.
- The normalized first-order model estimates `alpha=a/C` and `beta=b/C`; `C=1` is a normalization because absolute capacity is not identifiable from these signals alone.
- Four separate simulated profiles train the model and one separate profile is held out. Fault tests use 20 seeds per fault type and severity.
- The `current`, `tach`/speed, and `temp_motor` entries were already present in the assumed SIMULATED sensor catalogue. MotorTwin is registered with these IDs by `scripts/run_motor_twin.py`.
- MachineTwin now consumes the motor, gearbox, and driven-bearing Component interface; applies the assumed graph gains/delays; estimates throughput; and returns a CANDIDATE root chain or inconclusive when onsets overlap or data is missing.
- `scripts/run_machine_scenarios.py` runs 20 seeds for each of five scenarios plus 30-minute healthy runs. Scenario outputs are SIMULATED and stored under `results/machine/`.
- The all-seed injected event log and component transitions are in `event_log.csv` and `scenario_state_changes.csv`; `registry_final.csv` and the SQLite registry are a traceable representative run.
- Maintenance rules, the self-contained status HTML, and the one-command demo summary are implemented in the optional extras.
# Day 15 status

Branch `day15-gui` adds separate simulator and digital-twin localhost apps,
sensor streaming, optional truth evaluation overlay, code map, walkthrough,
and a simulated conveyor component. The conveyor results are written to
`results/conveyor/metrics.csv`. GUI and conveyor thresholds and physical values
remain demo assumptions. IMS replay is not wired into the GUI yet.
