# Industrial Physical AI: bearing failure prediction

## GUI

Run both independent localhost apps:

```bash
python scripts/run_gui.py
```

- Physical AI Simulator: `http://127.0.0.1:8001`
- Digital Twin Monitor: `http://127.0.0.1:8002`
- The simulator produces sensor data and displays its own ground truth.
- The monitor consumes the sensor stream and estimates component and machine health.
- The monitor never receives ground truth unless the separate evaluation overlay is enabled.
- The pages use locally bundled Plotly.js and work offline.

Screenshots were skipped because Playwright is not installed in this environment.
See [docs/GUI.md](docs/GUI.md), [docs/CODE_MAP.md](docs/CODE_MAP.md), and
[docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) for the app routes and code paths.

**Limitations:** data is simulated except for prior offline IMS analyses; the
conveyor and machine couplings are assumed; one machine is modeled; both apps
bind to localhost and have no authentication; real IMS replay is not connected
to this GUI branch.

## Conveyor

The conveyor component models belt speed, pulley speed, belt-scale throughput,
idler vibration, and idler temperature. Its assumed faults are belt slip, belt
damage, idler seizure, material jam, and mistracking. The conveyor twin ranks
rule-based candidate causes; these signals are **SIMULATED** and the couplings
are **ASSUMED**.

Run the component batch:

```bash
python scripts/run_conveyor_twin.py
```

| Fault | Severity | Detection | Mean delay (s) | Correct cause | False alarms / hr |
|---|---:|---:|---:|---:|---:|
| Belt slip | 0.2 | 100% | 3.00 | 100% | 0.00 |
| Belt slip | 0.4 | 100% | 1.00 | 100% | 0.00 |
| Belt slip | 0.6 | 100% | 0.00 | 100% | 0.00 |
| Belt damage | 0.2 | 100% | 6.15 | 100% | 0.00 |
| Belt damage | 0.4 | 100% | 2.00 | 100% | 0.00 |
| Belt damage | 0.6 | 100% | 1.00 | 100% | 0.00 |
| Idler seizure | 0.2 | 100% | 2.00 | 100% | 0.00 |
| Idler seizure | 0.4 | 100% | 0.00 | 100% | 0.00 |
| Idler seizure | 0.6 | 100% | 0.00 | 100% | 0.00 |
| Material jam | 0.2 | 100% | 1.00 | 100% | 0.00 |
| Material jam | 0.4 | 100% | 0.00 | 100% | 0.00 |
| Material jam | 0.6 | 100% | 0.00 | 100% | 0.00 |
| Mistracking | 0.2 | 100% | 14.00 | 100% | 0.00 |
| Mistracking | 0.4 | 100% | 4.00 | 100% | 0.00 |
| Mistracking | 0.6 | 100% | 2.00 | 100% | 0.00 |

Takeaway: the assumed features separated all simulated cases in these 20-seed
batches, but the perfect cause rate and zero false alarms reflect this
simulator’s built-in signatures and do not establish real conveyor performance.

![SIMULATED conveyor twin evidence](figures/conveyor_twin_timeline.png)

This repository contains an earlier Day 4/5 synthetic experiment and a new,
teaching-oriented bearing pipeline. The new pipeline extracts eleven vibration
features, fits baseline-only anomaly detectors, applies a five-snapshot alarm
rule, and includes a simple RUL extrapolation. `SIMULATED` results come from
the included generator. Results from IMS measurements must be labelled `REAL`.
The Kaggle mirror yielded 968 `2nd_test` files before the download ran out of
disk space. One was truncated, so the baseline uses 967 valid files out of the
984 expected. The data are under the git-ignored `data/ims/2nd_test/`.

## Setup and run

Use Python 3.10 or newer:

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q
python3 scripts/run_simulated.py
```

For the earlier experiments, run `python3 src/sim_experiment.py` and (after
placing the IMS data) `python3 src/ims_baseline.py`. Those older scripts use a
different six-feature model and three-check alarm. Their previously recorded
numbers do not reproduce the new method.

## Data

Put extracted timestamp-named IMS files in `data/ims/1st_test`, `2nd_test`,
and `4th_test`. The `4th_test` folder is the 3rd test in the project brief.
See [data/README.md](data/README.md). Raw data are git-ignored. To inspect file
counts, channel counts, timestamps, gaps, and malformed files, run:

```bash
python3 scripts/inspect_ims.py
```

This checkout's data came from the [Kaggle bearing-dataset mirror](https://www.kaggle.com/datasets/vinayak123tyagi/bearing-dataset), which redistributes the NASA/IMS run. The original source is the [NASA IMS dataset page](https://data.nasa.gov/dataset/ims-bearings). The Kaggle archive is large and needs several gigabytes of free space to download and extract.

## Method

Each file is expected to contain 20,480 rows and four or eight tab-separated
channels, sampled at 20 kHz. The configured bearing frequencies are shaft
33.3 Hz, BPFO 236.4 Hz, BPFI 296.9 Hz, BSF 139.9 Hz, and FTF 14.8 Hz. The
features are RMS, absolute peak, kurtosis, skewness, crest factor, log RMS in
0–1, 1–3, 3–6, and 6–10 kHz, plus envelope-spectrum peak-to-median ratios over
1–3× BPFO and 1–3× BPFI. Mahalanobis uses the first nine features after
standardization with Ledoit-Wolf covariance. The envelope features are left
out of that general novelty distance because they are targeted defect
indicators and could otherwise be counted twice. The baseline is the initial
10%, 15%, 20%, 30%, or 40% of the run; threshold is baseline mean plus three
standard deviations; five consecutive exceedances trigger an alarm.

RUL is an exploratory straight-line projection of the smoothed anomaly score
to a failure score taken from a reference run. Real fault onset is unknown in
IMS, and a reference score level does not make the estimate ground truth.

## Previous saved work

The prior synthetic run and its plots remain under `results/day4_*.csv`,
`figures/`, `docs/proof.html`, and `reports/Day4_Day5_Report.md`. The saved
simulation is synthetic, not real-machine evidence. See
[docs/EXPLAINED.md](docs/EXPLAINED.md) for a file-by-file guide.

## Day 9: physics-based degradation model and bearing life

The Day 9 health index reuses the six-feature IsolationForest score, standardizes
it using only the first 135 snapshots, applies a positive softplus mapping,
log10-transforms it, and smooths it with EWMA alpha 0.15. The monotone
exponential model is physics-motivated by accelerating damage growth; it is not
a PINN. Both linear and exponential fits use only post-onset observations up to
each prospective cutoff. Onset sensitivity uses the `iforest_6` alarm at 627,
RMS at 532, and `iforest_5` at 647.

Run the analysis and life report with:

```bash
python3 scripts/run_degradation.py
python3 scripts/bearing_life_report.py
```

The second command reports revolutions observed and computes ISO 281 L10 only
when both `--C` and `--P` are supplied. No ZA-2115 load rating is assumed.

### Prospective fit results

Times are hours since each onset. `T_act` is the first measured crossing of
`L_f`; `error_h = T_hat - T_act`. Held-out RMSE is in health-index units.
`L_f` is the median of the last 10 valid HI values.
Only the RMS-onset 25% cutoff occurs before its observed proxy crossing. The
other cutoff rows are retrospective fit diagnostics because `T_act` already
occurred by the training cutoff; their errors should not be read as prospective
forecast performance.

| Onset | Cutoff | Model | T_hat (h) | T_act (h) | Error (h) | Held-out RMSE |
|---|---:|---|---:|---:|---:|---:|
| iforest_6 (627) | 25% | Linear | 12.166 | 12.500 | -0.334 | 0.434 |
| iforest_6 (627) | 25% | Exponential | 12.166 | 12.500 | -0.334 | 0.434 |
| iforest_6 (627) | 50% | Linear | 18.076 | 12.500 | 5.576 | 0.172 |
| iforest_6 (627) | 50% | Exponential | 18.076 | 12.500 | 5.576 | 0.172 |
| iforest_6 (627) | 75% | Linear | 25.076 | 12.500 | 12.576 | 0.079 |
| iforest_6 (627) | 75% | Exponential | 25.076 | 12.500 | 12.576 | 0.079 |
| rms (532) | 25% | Linear | 26.549 | 28.333 | -1.785 | 0.480 |
| rms (532) | 25% | Exponential | 26.544 | 28.333 | -1.789 | 0.480 |
| rms (532) | 50% | Linear | 28.724 | 28.333 | 0.391 | 0.480 |
| rms (532) | 50% | Exponential | 28.724 | 28.333 | 0.391 | 0.480 |
| rms (532) | 75% | Linear | 39.822 | 28.333 | 11.488 | 0.216 |
| rms (532) | 75% | Exponential | 39.822 | 28.333 | 11.489 | 0.216 |
| iforest_5 (647) | 25% | Linear | 8.943 | 9.167 | -0.224 | 0.387 |
| iforest_5 (647) | 25% | Exponential | 9.041 | 9.167 | -0.126 | 0.606 |
| iforest_5 (647) | 50% | Linear | 17.325 | 9.167 | 8.158 | 0.055 |
| iforest_5 (647) | 50% | Exponential | 17.325 | 9.167 | 8.158 | 0.055 |
| iforest_5 (647) | 75% | Linear | 19.426 | 9.167 | 10.259 | 0.053 |
| iforest_5 (647) | 75% | Exponential | 19.426 | 9.167 | 10.260 | 0.053 |

See [results/ims_degradation.csv](results/ims_degradation.csv) for all 18
onset/cutoff/model combinations and [results/ims_degradation.json](results/ims_degradation.json)
for configuration and interpretation notes. The figure is
[figures/ims_degradation_fit.png](figures/ims_degradation_fit.png).

**Figure caption:** L_f is the end-of-record level of an incomplete run, not a
confirmed failure level.

### Limitations

- This is one incomplete run of one bearing; do not generalize its results.
- There is no verified failure time. `T_act` is an observed crossing of a
  proxy level, not actual failure time, and forecast errors are relative to it.
- `L_f` is the end-of-record proxy, not a confirmed failure level.
- Exponential growth is a physics-motivated assumption and may not describe
  this bearing's degradation.
- Only 967 valid snapshots were analyzed; 17 expected snapshots are missing or
  unusable.

The bearing life utility defaults to p=10/3 for the IMS double-row roller
bearing. Observed revolutions are calculated from valid snapshots, 10 minutes
per snapshot, and the 2000 rpm experiment speed. See [docs/concepts.md](docs/concepts.md)
for the concept notes and model distinctions.

## Multi-agent prototype

Run the small channel-agent and coordinator demo with:

```bash
python3 scripts/run_multi_agent_demo.py
```

Each sample agent monitors one of the four numeric IMS channels. It uses the
first 135 RMS values as its baseline and raises a local alarm after three
consecutive scores exceed three baseline standard deviations. The coordinator
receives those channel scores and, once agents alert, reports the highest-score
channel as a **candidate source**. This ranking is not a verified diagnosis.

On the available IMS run, independent channel alarms began at snapshot 532 for
channel 1, 775 for channel 2, 891 for channel 3, and 655 for channel 4. The
coordinator selected channel 1 as its candidate on 435 snapshots with at least
one active alert. The data have no fault-source labels, and the mapping from
these four columns to physical bearings has not been verified here, so these
observations do not establish which bearing caused the vibration.

The same script runs 100 repeat simulations at each assumed neighbor-leakage
level from 0.0 to 0.9. A single known fault is injected into simulated channel
2. At leakage 0.2, independent agents raised an average of 0.55 false channel
alerts (out of the other three channels); the coordinator ranked the injected
channel first in 100% of post-fault snapshots. At leakage 0.6, independent
agents averaged 3.00 alerted channels, including 2.00 false channels, while
the coordinator again ranked the injected source first in 100% of snapshots.
These results describe the declared synthetic score-leakage setup only. They
do not measure coupling on the IMS rig.

The outputs are [results/multi_agent/ims_channel_agents.json](results/multi_agent/ims_channel_agents.json)
and [results/multi_agent/synthetic_leakage_sweep.csv](results/multi_agent/synthetic_leakage_sweep.csv).
The leakage levels, threshold, noise, topology, and trial count are named in
the simulation code so the assumptions can be changed and rerun.

## Digital twin of a running bearing (simulated)

This is a software bearing that produces vibration chunks while it runs. A
local Python generator passes timestamped chunks to a twin object; the twin
updates its estimated condition after each chunk. This is a simulated data
stream, not a network connection or real bearing data.

```text
Machine -> stream -> Twin -> current condition
```

The demo runs a 30-minute simulated timeline with impact, lubrication loss,
overload, intermittent race fault, and progressive degradation. It also runs
20 repeat simulations for each event kind. Fault waveforms, durations, severities,
speed ramp, CUSUM limits, and progressive trend durations are assumptions with
named parameters in `src/twin/` and `scripts/run_twin_demo.py`.

Run it with:

```bash
python3 scripts/run_twin_demo.py
```

### Batch results

Detection delay is seconds from the injected event start to the first twin
transient/progressive state. False alarms are distinct alarm episodes on the
60-second healthy lead-in, expressed per hour. Correct class compares the twin
state with transient versus progressive ground truth in this simulation.

| Simulated kind | Runs | Detection rate | Mean delay (s) | False alarms / healthy hour | Class correct rate |
|---|---:|---:|---:|---:|---:|
| impact | 20 | 100% | 0.00 | 21.00 | 100% |
| lubrication_loss | 20 | 100% | 0.00 | 0.00 | 100% |
| overload | 20 | 100% | 0.00 | 0.00 | 100% |
| intermittent_race_fault | 20 | 100% | 0.00 | 0.00 | 100% |
| progressive_fault | 20 | 100% | 140.25 | 0.00 | 100% |

Figures: [SIMULATED twin timeline](figures/twin_timeline.png) and
[SIMULATED event-class confusion](figures/twin_confusion.png). Ground truth,
state-change log, detailed trace, and metrics are under `results/twin/`.

### Limitations

- SIMULATED only; no transient-fault recordings from a real bearing were used.
- Fault shapes, speeds, loads, severity, and durations are assumed signal-level
  models, not measured parameters for the IMS rig.
- State rules use simple thresholds and CUSUM, so apparent 100% detection in
  these runs is not evidence of real-machine performance. The impact healthy
  lead-in had 21 alarm episodes per hour after scaling its short 60-second
  observation, which is a clear false-alarm weakness.
- This is a signal-level model, not finite-element or geometry-resolved physics.
- A 20,480-sample payload is sent once per simulated second (about 1.024 s of
  samples at 20 kHz); timestamps represent gateway message time.
- Default dropout probability is zero; dropout behavior is configurable and
  tested separately.

## Root cause analysis (bearings)

The RCA code reuses the existing bearing frequency constants in
`src/features/bearing.py`. It extracts envelope line scores at BPFO, BPFI, 2xBSF,
and FTF, plus impulsiveness, high/low band energy, and shaft harmonics. Simple
rules rank the likely cause. Close scores or weak evidence produce
`inconclusive`.

```text
healthy baseline windows -> signature reference -> vibration window -> ranked cause and evidence
```

Run the SIMULATED sweep and the single-run IMS check with:

```bash
python3 scripts/run_rca_sim.py
python3 scripts/run_rca_real.py
```

### SIMULATED sweep

Each case has 20 seeded runs. Severity levels are assumptions in the simulator.

| Cause | Severity | Top-1 | Top-2 | Inconclusive |
|---|---|---:|---:|---:|
| healthy | low | 1.00 | 1.00 | 0.00 |
| healthy | medium | 1.00 | 1.00 | 0.00 |
| healthy | high | 0.85 | 0.85 | 0.15 |
| outer race | low | 1.00 | 1.00 | 0.00 |
| outer race | medium | 1.00 | 1.00 | 0.00 |
| outer race | high | 1.00 | 1.00 | 0.00 |
| inner race | low | 1.00 | 1.00 | 0.00 |
| inner race | medium | 1.00 | 1.00 | 0.00 |
| inner race | high | 1.00 | 1.00 | 0.00 |
| roller | low | 1.00 | 1.00 | 0.00 |
| roller | medium | 1.00 | 1.00 | 0.00 |
| roller | high | 1.00 | 1.00 | 0.00 |
| impact | low | 0.00 | 0.20 | 0.75 |
| impact | medium | 0.35 | 1.00 | 0.65 |
| impact | high | 1.00 | 1.00 | 0.00 |
| lubrication loss | low | 0.00 | 1.00 | 1.00 |
| lubrication loss | medium | 1.00 | 1.00 | 0.00 |
| lubrication loss | high | 1.00 | 1.00 | 0.00 |
| overload | low | 0.00 | 0.95 | 0.05 |
| overload | medium | 1.00 | 1.00 | 0.00 |
| overload | high | 1.00 | 1.00 | 0.00 |

Low-severity impact and lubrication-loss diagnosis is poor. The confusion
counts are in [results/rca/sim_confusion.csv](results/rca/sim_confusion.csv),
and [the SIMULATED figure](figures/rca_confusion.png) shows the same results.
Per-run evidence is saved in `results/rca/sim_trials.csv`.

### REAL IMS check

The script averages five consecutive first-channel snapshots for each window.
The windows are snapshots 50–54, 627–631, and 962–966. The ranked top causes
were:

| Window | Top cause | Top evidence |
|---|---|---|
| Early baseline, 50–54 | healthy | BPFO family 1.16 times its baseline reference |
| iforest_6 alarm, 627–631 | outer race | BPFO family 4.24 times baseline |
| Last valid, 962–966 | outer race | BPFO family 3.22 times baseline |

This is **consistent** with the recalled statement “outer-race failure on
bearing 1 in 2nd_test,” which is **UNVERIFIED, verify against the readme**.
The IMS channel-to-bearing mapping is also UNVERIFIED. This single run does
not validate the diagnosis. Details are in
[results/rca/real_ims_rca.json](results/rca/real_ims_rca.json) and
[the REAL IMS envelope figure](figures/rca_real_envelope.png).

### RCA limitations

- The simulator uses assumed fault shapes and severity levels.
- The diagnosis uses simple thresholds. Results are weak for low-severity
  impact and lubrication loss.
- The real check uses one run, one channel, and five-snapshot averaged windows.
- The recalled outer-race readme fact is UNVERIFIED. Verify against the readme.
- The channel-to-bearing mapping is UNVERIFIED, and the RCA has no confirmed
  fault labels for independent validation.

## Second component and machine twin (start)

The shared interface is `src/components/base.py`. BearingTwin and GearTwin both
implement it. The gearbox simulator produces a gear mesh frequency from the
assumed 24-tooth gear and shaft speed. Its twin tracks gear mesh amplitude and
sideband energy against its first ten healthy messages. The machine twin
reports the worst component state and lists components that are not healthy.

```text
bearing stream -> BearingTwin --+
                                +-> MachineTwin -> machine condition
gearbox stream -> GearTwin -----+
```

Run the SIMULATED 20-minute two-component demo with:

```bash
python3 scripts/run_machine_demo.py
```

The bearing impact starts at minute 5. The gear chip starts at minute 10 and
continues through the end of the demo. The bearing entered transient state at
299 s, recovered at 330 s, and returned healthy at 331 s. The gearbox entered
transient state at 600 s and progressive degradation at 721 s. The machine
state followed the gearbox after its chip remained active. The log is
[results/machine/demo_log.csv](results/machine/demo_log.csv), and the figure is
[figures/machine_timeline.png](figures/machine_timeline.png).

| Time | Component condition | Machine condition |
|---:|---|---|
| 299 s | Bearing transient event | transient event |
| 330 s | Bearing recovered | recovered |
| 331 s | Bearing healthy | healthy |
| 600 s | Gearbox transient event | transient event |
| 721 s | Gearbox progressive degradation | progressive degradation |

### Machine twin limitations

- Gear signals and faults are SIMULATED with assumed tooth count, amplitudes,
  noise, sidebands, and growth rates.
- The rules use GMF amplitude, sideband energy, and simple CUSUM thresholds.
- Day 11's MachineTwin only combined states. Day 12 adds an assumed dependency
  graph and throughput estimate, but physical coupling still needs real
  relationships and measurements.
- The bearing component still uses the existing signal-level simulator and
  does not use real gearbox measurements.

### Day 11 implementation choices

- RCA severity values are 0.35, 1.0, and 2.0 for low, medium, and high. The
  synthetic high-severity diagnosis test uses 3.0.
- RCA uses five healthy reference windows, a 3% frequency tolerance, three
  inspected harmonics, a 2.0 line-ratio threshold, a 0.55 cause-score
  threshold, and a 0.12 inconclusive margin.
- The RCA frequency signatures scale the repository's existing geometry
  frequencies using current shaft rpm. The simulator runs at 2000 rpm and
  20 kHz with 20,000 samples per diagnostic window.
- Real windows average five signals. Their indices are fixed to the known 967
  valid snapshot run. The recalled outer-race fact and channel mapping remain
  marked UNVERIFIED.
- Gear tooth count is assumed to be 24 because gearbox geometry was not
  provided. Wear growth uses a 300 s time scale. The demo uses a 20-minute
  run, impact at 300 s, and chip at 600 s.
- Run project checks with
  `PYTHONPATH=fedex-hackathon/backend python3 -m pytest -q` because plain pytest
  also discovers that separate folder's tests. Run `pyflakes src scripts tests`
  for lint checks.

## Sensors and data capture

`config/sensors.yaml` is a **SIMULATED** catalogue of assumed typical sensor
values, not manufacturer specifications. It covers the motor, gearbox, two
gearbox bearings, and driven bearing. The local DAQ emits per-sensor rates,
clock offset/jitter, and optional dropout windows. `src/sensing/schema.py`
checks rate, units, timestamps, clipping, stale values, and gaps.

Run `python3 scripts/make_sensor_table.py` to regenerate `docs/SENSORS.md`, or
`python3 scripts/run_registry_demo.py` for the 30-minute rig capture and
`results/sensing/data_quality_demo.csv`.

Limitations: every added sensor value and physical response is assumed and
SIMULATED. The DAQ is a local generator, not a networked acquisition device.
The sensor table is `docs/SENSORS.md`, and the dropout quality output is
`results/sensing/data_quality_demo.csv`.

## Component registry and tracking

`src/registry/registry.py` maps sensor IDs to twins, stores component state,
event traceability, and sensor quality in SQLite, and exports CSV files.
Run `python3 scripts/run_registry_demo.py`. The final status is in
`results/registry/final_status.csv`; events record supporting sensor and
feature names.

Limitations: status history is demonstrated for the attached bearing and
gearbox twins. Other catalogued subcomponents are inventory entries without
their own real sensor streams or calibrated twin.
The timeline is `figures/registry_timeline.png`.

## Gearbox on real data

The selected candidate is the Kaggle mirror of the PHM 2009 gearbox fault
dataset. Its card reports 394.96 MB and 110 files, but lists the license as
Unknown. It points to an included `readme2.docx` for details. The accessible
card does not state sample rate, load levels, run-to-condition mapping, or
units, so the analysis does not guess them. See
[`docs/GEARBOX_DATASET.md`](docs/GEARBOX_DATASET.md) and
[`docs/KAGGLE_SETUP.md`](docs/KAGGLE_SETUP.md).

```bash
python3 scripts/run_gearbox_real.py --sample 12
python3 scripts/run_gearbox_real.py
python3 scripts/run_gearbox_twin_real.py
```

Current status:

| Result | Status |
|---|---|
| Cold-start detection vs supervised classifier | Not run: Kaggle data and verified manifest unavailable |
| Per-load performance and feature ablation | Not run: load metadata not available |
| Real vs SIMULATED feature direction and ratio | Real side not run; simulated ratios are in `results/gearbox_real/simulated_comparison.csv` |
| GearTwin replay | Not run: data unavailable; joined stream will be labelled SEMI-SYNTHETIC |

![Real gearbox result status](figures/gearbox_real_summary.png)

Limitations: no real-data performance claim is made; the Kaggle card's license
is Unknown; data rate, physical units, tooth geometry, load, and exact run
labels remain unverified; the loader requires metadata transcribed from the
dataset documentation; all available fault waveforms in the comparison are
SIMULATED.

## Motor twin

The motor twin compares measured temperature with a fitted first-order thermal
response. Run the profile fit and fault batch with:

```bash
python3 scripts/run_motor_twin.py
```

The fit uses four whole SIMULATED training profiles and one held-out profile.
It estimates the normalized coefficients `a/C` and `b/C` because absolute
thermal capacity is not identifiable from current/temperature alone.

| SIMULATED fault | Detection | Delay range across 3 severities | Correct state label |
|---|---:|---:|---:|
| Cooling loss | 100% | 65.3–126.6 s | 100% progressive |
| 60-second overload | 100% | 0.0–0.15 s | 100% transient |
| Stuck temperature | 100% | 9 s | 100% data gap |
| Temperature dropout | 100% | 0 s | 100% data gap |

Held-out thermal fit RMSE was **0.0441 degC** using four training profiles
and a separate held-out profile. Across 20 separate healthy profiles (3.33
healthy hours), the tuned threshold produced 0 false alarms. The threshold was
tuned on another 20 simulator profiles, so these figures are not real-motor
validation. Full rows are in `results/motor/metrics.csv` and `fit.csv`.

![SIMULATED motor twin thermal fit](figures/motor_fit.png)

![SIMULATED motor fault timelines](figures/motor_twin_timeline.png)

Limitations: motor profiles are SIMULATED; no real thermal profile is used;
temperature model coefficients are not calibrated for a physical motor;
thresholds are simulator-tuned; the thermal residual has not been validated
against field data; absolute heat capacity is normalized to one.

## Machine twin (bearing, gearbox, motor)

The machine combines the existing bearing and gearbox twins with the motor
thermal twin. The graph in `config/machine.yaml` is explicitly assumed; machine
root chains are CANDIDATE, and missing/overlapping evidence returns
`inconclusive`.

```bash
python3 scripts/run_machine_scenarios.py
python3 scripts/make_status_report.py
```

The scenario script runs 20 seeds each for motor cooling loss, gear chip,
bearing impact, overlapping faults, and a sensor dropout burst. It also
measures false alarms over 30 healthy minutes per seed.

| SIMULATED scenario | Candidate or appropriate abstention | Chain correct | False alarms/hr |
|---|---:|---:|---:|
| Motor cooling loss | 20/20 | 20/20 | 0.00 |
| Gear chip | 20/20 | 20/20 | 0.00 |
| Bearing impact | 20/20 | 20/20 | 0.00 |
| Two overlapping faults | 20/20 inconclusive | 20/20 | 0.00 |
| Sensor dropout | 20/20 inconclusive | 20/20 | 0.00 |

Healthy false alarms were measured on 20 independent 30-minute runs (10 total
healthy hours). These perfect scenario results check the synthetic rule
wiring; they do not validate fault localization on a physical machine.
| Event and state history | `results/machine/event_log.csv`, `scenario_state_changes.csv`, `registry_final.csv` |

![SIMULATED machine scenario strips](figures/machine_scenarios.png)

![SIMULATED machine candidate confusion](figures/machine_confusion.png)

The self-contained HTML snapshot is `reports/machine_status.html`.

Limitations: graph gains, delays, sensor effects, and throughput are assumptions;
scenario traces are SIMULATED; the one-second step is not a real-time control
loop; CANDIDATE chains do not establish physical causality; there is no
field-validated coupling model.

## One-command demo

Run all available Day 13/14 paths and write a summary from saved outputs:

```bash
python3 scripts/run_all_demo.py
```

It skips the real gearbox run when data or its verified metadata manifest is
missing and writes `results/DEMO_SUMMARY.md`.

## Computation study

Run `python3 scripts/run_compute_study.py`. It reports per-sensor calculated
float32 data volume, measured feature/twin time and platform, a 30-minute
healthy false-alarm count, and raw-fed versus feature-fed results. The graphic
is `figures/compute_volume_vs_time.png`.

Limitations: rates and feature payload size are assumed. Timings are measured
on one machine and vary by hardware/load. Rigs-per-machine is a direct estimate.
The output records the platform. On the captured run the measured three-bearing,
gearbox, and motor-feature processing factor was about 0.0087 seconds per
simulated second, giving an inference-path estimate of about 115 rigs. Scalar
channel validation and database writes are outside that timing. The float32 volume
calculation was about 1.58 GB/hour raw versus 0.55 MB/hour feature payload.
Feature-fed and raw-fed states agreed on the seeded event, with zero false
alarms in each 30-minute healthy stretch. These results describe this code and
machine only.

## Gearbox data and sensor ablation

Run `python3 scripts/run_sensor_ablation.py`. It compares mesh amplitude with
mesh plus FM4 and sideband-level indicators and writes
`results/sensing/sensor_ablation.csv` and `figures/sensor_ablation.png`.
Gear indicators and their simplified definitions are in
`src/gearbox/features.py`.

Limitations: results are SIMULATED with assumed 24-tooth geometry and fault
shapes. Temperature/current aid uses explicit simple rules. The low-frequency
speed estimator can mistake unrelated vibration for shaft speed.
In the current medium-severity ablation, temperature changed none of the
recorded rates. Motor current raised overload detection from 95% to 100%, and
tachometer raised wear detection from 55% to 95%. Impact was detected in 55%
of trials with every sensor subset, so the simple rules remain weak for that
simulated cause. The speed estimator's clean simulated error was 4.79 rpm.

## Connections and throughput

`config/machine.yaml` documents assumed dependency gains and delays.
`MachineTwin` reports the worst state, a throughput estimate, and a
**CANDIDATE** first-failing component. Run
`python3 scripts/run_cascade_demo.py`; see `results/machine/cascade_log.csv`
and `figures/cascade_timeline.png`.

Limitations: dependency graph and capacity mapping are assumptions. The
candidate is not a diagnosis, and the simulation does not prove physical
cascading failure or throughput loss on a real machine.
For this scenario the gearbox was the correct first-source candidate in 20/20
seeded runs. The demo entered gearbox transient state at 480 seconds and
progressive degradation at 660 seconds. The bearing impact entered transient
state at 900 seconds. The throughput estimate fell from 1.0 to 0.8 and then
0.2 while the simulated gear fault remained active.

## Day 12 report outputs

Run `python3 scripts/make_day12_report_assets.py` after the result scripts to
regenerate `docs/COMPONENT_INVENTORY.md`, `figures/system_architecture.png`,
and `results/summary_tables.md`. See `docs/STATE.md` and `docs/DECISIONS.md`
for completion status and choices.
