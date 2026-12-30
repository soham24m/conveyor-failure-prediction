# Gearbox dataset

## Selected source

- Name: **Gearbox Fault Detection Dataset, PHM 2009 (NASA)**
- Kaggle URL: <https://www.kaggle.com/datasets/hetarthchopra/gearbox-fault-detection-dataset-phm-2009-nasa>
- Dataset ID for Kaggle CLI: `hetarthchopra/gearbox-fault-detection-dataset-phm-2009-nasa`
- Upstream attribution in the Kaggle card: PHM Data Challenge 2009 / NASA Dashlink resource 997 (<https://c3.ndc.nasa.gov/dashlink/resources/997/>).
- Kaggle card license: **Unknown**. This is not an assertion that the upstream material has no license; check the included documentation and upstream terms before redistributing.
- Kaggle page size: **394.96 MB** (version 1, as displayed by Kaggle). No raw data was downloaded for this run.
- Kaggle page summary: **110 files**. The preview for `Run_1.csv` shows **3 columns** and a size of **3.59 MB**.
- Preview column labels: `Input Side Accelerometer`, `Output side Accelerometer`, `Tachometer Reading`.
- Quoted dataset description: “Basically, this dataset is used to find outliers and detect possible faults in gearbox readings (accelerometer and tachometer).”

## What is and is not established from the accessible card

The description says the challenge concerns fault detection and magnitude estimation for a generic gearbox, using accelerometer data and bearing geometry information. It points readers to `readme2.docx` for the dataset description. The card does not state the sampling rate, physical units, load levels, exact run-to-condition mapping, tooth count, shaft speed, or whether the listed three preview columns are identical for every run. Those fields are **not stated on the accessible card** and are not inferred here. The classes and per-recording metadata must be transcribed from the dataset's included documentation before analysis.

| Item | Recorded fact |
|---|---|
| Data files | 110 files reported on the page; the visible preview is `Run_1.csv`; the card references `readme2.docx` |
| Sensors | Input-side and output-side accelerometer columns plus tachometer reading in the `Run_1.csv` preview |
| Sampling rate | Not stated on accessible card |
| Load levels | Not stated on accessible card |
| Classes / run mapping | Not stated on accessible card; do not infer from the run number |
| Units | Not stated on accessible card |
| Exact included license | Unknown on Kaggle |

## Local format and analysis status

The loader expects the Kaggle files in ignored `data/gearbox/` and a verified `metadata.csv` alongside them. Required manifest columns are `file,recording_id,condition,sampling_rate_hz,accel_column`; optional columns are `load,shaft_speed_rpm,tooth_count`. Fill values from `readme2.docx` or another included dataset document, not from filename guesses. Missing source data or manifest causes an explicit skip in the runner.

Real-data analyses are **not run: data unavailable**. No real-data score or fault result is reported in this repository.
