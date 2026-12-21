# Industrial Physical AI: bearing failure prediction

This repository contains an earlier Day 4/5 synthetic experiment and a new,
teaching-oriented bearing pipeline. The new pipeline extracts eleven vibration
features, fits baseline-only anomaly detectors, applies a five-snapshot alarm
rule, and includes a simple RUL extrapolation. `SIMULATED` results come from
the included generator. Results from IMS measurements must be labelled `REAL`.
No real IMS dataset is currently present in this checkout.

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

For the NASA archive download, see the [NASA IMS dataset page](https://data.nasa.gov/dataset/ims-bearings).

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
