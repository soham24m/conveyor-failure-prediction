# Conveyor bearing failure prediction baseline

Python implementation of the Day 4 synthetic cold-start experiment and Day 5 IMS bearing baseline. Synthetic data and any real data are saved separately. The scripts use fixed seeds and write machine-readable results below `results/`.

## Setup and commands

From this folder, with Python 3.10 or newer:

```bash
python3 -m pip install -r requirements.txt
python3 src/sim_experiment.py
python3 src/ims_baseline.py
```

The Day 4 run extracted features from 6,000 half-second signals and fit the models for the baseline and four stress scenarios in 42.80 seconds on the implementation machine (Python 3.14, Apple Silicon). Runtime varies by CPU. Day 5 needs the IMS archive placed as described below.

## IMS data setup

Download `IMS.zip` from the [NASA IMS Bearings dataset page](https://data.nasa.gov/dataset/ims-bearings) (the resource is labelled `IMS.zip`; NASA also lists the historical mirror at [NASA PCoE data repository](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/)). Extract it and copy the directory named `2nd_test` under `data/ims/`, so individual timestamp-named text files are at `data/ims/2nd_test/<timestamp>`. Do not rename or reformat the files. The loader reads the first numeric column, corresponding to bearing 1.

If that archive is unavailable, place the extracted 2nd_test directory at the path above. `python3 src/ims_baseline.py` will report the missing path and exit without producing fabricated real-data results.

## Method details

Per file, the scripts compute RMS, absolute peak, Pearson kurtosis, crest factor, skewness, and squared envelope-spectrum energy within ±5 Hz of 236 Hz after a 3rd-order 2.5–5 kHz Butterworth resonance band-pass. The simulator's periodic knocks excite a damped 4 kHz ring-down, whose envelope repeats at 236 Hz. IsolationForest is fit only on the initial 14% and higher anomaly scores mean more anomalous. The threshold is training mean plus three population standard deviations. Three consecutive above-threshold files trigger an alarm. RMS uses the same threshold rule. A lead time is measured from the first alarm file to the final file, at ten-minute intervals.

## Outputs

- `results/day4_results.csv`: mean and sample SD lead time, detected runs, and pre-fault false warnings by scenario and method.
- `results/day4_run_details.csv`: per-seed Day 4 outcomes.
- `results/day4_config.json`: simulation settings and seeds.
- `figures/day4_rms_and_iforest.png`: first baseline run RMS and five-feature IsolationForest score.
- `results/ims_results.csv`, `results/ims_features.csv`, `results/ims_config.json`, `figures/ims_baseline.png`: created only after IMS data is supplied.

## Proof the simulation is real

The saved run 1 signals, per-file feature and score table, data checks, plots, animation, and browser viewer are in `data/sim/`, `results/day4_data_check.md`, `figures/proof/`, and `docs/proof.html`. Regenerate the run 1 proof artifacts from the simulator with:

```bash
python3 src/create_day4_proof.py
```

Regenerate the ten-run result tables and the Day 4 overview figure with `python3 src/sim_experiment.py` first. Open `docs/proof.html` in a browser to view the proof page.

View the generated proof page: [docs/proof.html](docs/proof.html).
