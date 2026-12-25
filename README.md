# Industrial Physical AI: bearing failure prediction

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
