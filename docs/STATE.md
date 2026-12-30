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
