# Day 4 and Day 5: cold-start bearing failure prediction

## Objective

Compare a five-feature IsolationForest, a six-feature version that adds envelope energy, and an RMS threshold for early warning. Day 4 uses a specified synthetic drive-end bearing. Day 5 applies the same baseline to the first channel of the IMS 2nd_test run, when that data is available.

## Setup

The simulator uses 20 kHz, 0.5-second files every ten minutes, 600 files per run, 2000 rpm shaft vibration, 236 Hz impact repetition, ten independent seeds, and fault onset at file 350. Each model trains on the first 84 files. Its alarm threshold is the healthy training mean plus three population standard deviations; three consecutive values above threshold are required. Lead time is measured in ten-minute file intervals to file 599. The five stress scenarios are baseline, doubled noise, envelope frequency −3%, envelope frequency +3%, and a fault beginning in the last 5% of the training window.

The envelope feature uses a third-order Butterworth 156–316 Hz pre-filter, Hilbert envelope, then squared spectral energy within ±5 Hz of the requested frequency. All generated data are synthetic and are not evidence of real-machine performance.

## Day 4 results

See [`../results/day4_results.csv`](../results/day4_results.csv) for summary values and [`../results/day4_run_details.csv`](../results/day4_run_details.csv) for each seed. The figure is [`../figures/day4_rms_and_iforest.png`](../figures/day4_rms_and_iforest.png).

| Scenario | Method | Lead time mean ± SD (h) | Detected | False warnings before fault |
|---|---|---:|---:|---:|
| Baseline | IsolationForest, 5 features | 14.05 ± 1.58 | 10/10 | 0/10 |
| Baseline | IsolationForest, 5 + envelope | 17.70 ± 2.21 | 10/10 | 0/10 |
| Baseline | RMS threshold | Not detected | 0/10 | 0/10 |
| 2× noise | IsolationForest, 5 features | Not detected | 0/10 | 0/10 |
| 2× noise | IsolationForest, 5 + envelope | 3.83 ± 1.34 | 4/10 | 0/10 |
| 2× noise | RMS threshold | Not detected | 0/10 | 0/10 |
| Envelope −3% | IsolationForest, 5 features | 14.05 ± 1.58 | 10/10 | 0/10 |
| Envelope −3% | IsolationForest, 5 + envelope | 17.75 ± 2.42 | 10/10 | 0/10 |
| Envelope −3% | RMS threshold | Not detected | 0/10 | 0/10 |
| Envelope +3% | IsolationForest, 5 features | 14.05 ± 1.58 | 10/10 | 0/10 |
| Envelope +3% | IsolationForest, 5 + envelope | 15.95 ± 1.47 | 10/10 | 0/10 |
| Envelope +3% | RMS threshold | Not detected | 0/10 | 0/10 |
| 5% training contamination | IsolationForest, 5 features | 31.13 ± 2.03 | 10/10 | 0/10 |
| 5% training contamination | IsolationForest, 5 + envelope | 37.17 ± 5.43 | 10/10 | 0/10 |
| 5% training contamination | RMS threshold | Not detected | 0/10 | 0/10 |

The simulator reproduced the reference five-feature IsolationForest result closely: 14.05 h is 0.35 h higher than 13.7 h, and the sample SD 1.58 h is 0.08 h higher than 1.5 h. The envelope model gave 17.70 ± 2.21 h, which is 2.60 h and 0.51 h higher than the reference 15.1 ± 1.7 h. RMS did not alarm in any run, versus the reference 8.2 ± 1.5 h and 10/10 detections. Thus only the first method is close to the supplied earlier result. The 2× noise stress case reduced detection, especially for the envelope model; the frequency offset had little effect on the five-feature model because it does not use envelope energy. The contamination setting advances fault onset into the training window, so its longer measured lead time is not a directly comparable baseline result.

The reference report supplied with the task gives lead times of 13.7 ± 1.5 h (five-feature IsolationForest), 15.1 ± 1.7 h (plus envelope), and 8.2 ± 1.5 h (RMS), with 10/10 detections and 0/10 early false warnings. Computed differences and whether these values were reproduced are reported here only after the script runs; no parameters are adjusted to match the reference.

## Day 5 real-data baseline

The official NASA IMS archive was not included with this project at implementation time. Running the loader produced a `FileNotFoundError` for `data/ims/2nd_test/`; no real-data metrics or plot were created. NASA hosts `IMS.zip` at the [NASA IMS Bearings dataset page](https://data.nasa.gov/dataset/ims-bearings); the NASA PCoE repository also lists the direct archive at `https://phm-datasets.s3.amazonaws.com/NASA/4.+Bearings.zip`. Download the ZIP, extract it, and place the extracted `2nd_test` folder under `data/ims/` so timestamp-named files are directly inside `data/ims/2nd_test/`. See [`../README.md`](../README.md). The loader uses the first numeric channel (bearing 1), treats the first 14% as healthy, and writes outputs only after successful processing.

The requested real-versus-simulated comparison, envelope benefit on real data, and transfer test cannot be concluded without measurements. They must not be inferred from the simulator.

## Limitations and next actions

The simulator is hand-designed, uses a single fixed fault frequency, and represents degradation as growing periodic impacts. It may favour the envelope feature and does not model the operating variability or sensor/channel effects of a mine conveyor. The 236 Hz value is treated as the configured target rather than recalculated from detailed bearing geometry. The IMS run is a different bearing/system and its failure timeline is not a conveyor validation. After placing the dataset, run `python3 src/ims_baseline.py`, inspect the channel ordering and generated scores, then update the real-data findings from the saved CSV files.

