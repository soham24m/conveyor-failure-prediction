# Day 4 and Day 5: cold-start bearing failure prediction

## Objective

Compare a five-feature IsolationForest, a six-feature version that adds envelope energy, and an RMS threshold for early warning. Day 4 uses a specified synthetic drive-end bearing. Day 5 applies the same baseline to the first channel of the IMS 2nd_test run, when that data is available.

## Setup

The simulator uses 20 kHz, 0.5-second files every ten minutes, 600 files per run, 2000 rpm shaft vibration, 236 Hz impact repetition, ten independent seeds, and fault onset at file 350. Each model trains on the first 84 files. Its alarm threshold is the healthy training mean plus three population standard deviations; three consecutive values above threshold are required. Lead time is measured in ten-minute file intervals to file 599. The five stress scenarios are baseline, doubled noise, envelope frequency −3%, envelope frequency +3%, and a fault beginning in the last 5% of the training window.

The simulated impacts excite a damped 4 kHz resonance. The envelope feature uses a third-order Butterworth 2.5–5 kHz resonance pre-filter, Hilbert envelope, then squared spectral energy within ±5 Hz of the requested repetition frequency. All generated data are synthetic and are not evidence of real-machine performance.

## Day 4 results

See [`../results/day4_results.csv`](../results/day4_results.csv) for summary values and [`../results/day4_run_details.csv`](../results/day4_run_details.csv) for each seed. The figure is [`../figures/day4_rms_and_iforest.png`](../figures/day4_rms_and_iforest.png).

| Scenario | Method | Lead time mean ± SD (h) | Detected | False warnings before fault |
|---|---|---:|---:|---:|
| Baseline | IsolationForest, 5 features | 10.60 ± 4.95 | 10/10 | 0/10 |
| Baseline | IsolationForest, 5 + envelope | 11.87 ± 2.36 | 10/10 | 0/10 |
| Baseline | RMS threshold | Not detected | 0/10 | 0/10 |
| 2× noise | IsolationForest, 5 features | Not detected | 0/10 | 0/10 |
| 2× noise | IsolationForest, 5 + envelope | Not detected | 0/10 | 0/10 |
| 2× noise | RMS threshold | Not detected | 0/10 | 0/10 |
| Envelope −3% | IsolationForest, 5 features | 10.60 ± 4.95 | 10/10 | 0/10 |
| Envelope −3% | IsolationForest, 5 + envelope | 8.33 ± 3.45 | 10/10 | 0/10 |
| Envelope −3% | RMS threshold | Not detected | 0/10 | 0/10 |
| Envelope +3% | IsolationForest, 5 features | 10.60 ± 4.95 | 10/10 | 0/10 |
| Envelope +3% | IsolationForest, 5 + envelope | 7.42 ± 4.16 | 10/10 | 0/10 |
| Envelope +3% | RMS threshold | Not detected | 0/10 | 0/10 |
| 5% training contamination | IsolationForest, 5 features | 20.65 ± 7.35 | 10/10 | 0/10 |
| 5% training contamination | IsolationForest, 5 + envelope | 26.07 ± 4.59 | 10/10 | 0/10 |
| 5% training contamination | RMS threshold | Not detected | 0/10 | 0/10 |

After adding a damped 4 kHz resonance to the periodic impact train, the saved late-fault envelope spectrum has a clear peak at the 236 Hz repetition frequency. For run 1, the 236 Hz envelope amplitude is 0.01287 simulated units at file 580, compared with 0.00577 at healthy file 50. The model's first six-feature alarm for run 1 is file 501. The saved `data/sim/run1_signals.npz` contains 600 × 10,000 float32 samples (22,209,335 bytes); training uses file indices 0–83 only, which excludes the fault start at 350. Proof plots and the 100-frame animation are under `figures/proof/` and viewable at [`../docs/proof.html`](../docs/proof.html).

Compared with the supplied earlier baseline, the five-feature model is 3.10 h lower in mean lead time (10.60 versus 13.7 h) and 3.45 h higher in SD (4.95 versus 1.5 h). The envelope model is 3.23 h lower in mean (11.87 versus 15.1 h) and 0.66 h higher in SD (2.36 versus 1.7 h). RMS did not detect in any run, versus the reference 8.2 ± 1.5 h and 10/10 detections. These results are not a reproduction of the earlier figures. Doubling noise prevented detection by all methods. A ±3% envelope-frequency error reduced the envelope model's mean lead time in this simulator. The contaminated-training scenario begins fault activity at the end of the training window, so its lead times are not directly comparable to baseline.
## Day 5 real-data baseline

The official NASA IMS archive was not included with this project at implementation time. Running the loader produced a `FileNotFoundError` for `data/ims/2nd_test/`; no real-data metrics or plot were created. NASA hosts `IMS.zip` at the [NASA IMS Bearings dataset page](https://data.nasa.gov/dataset/ims-bearings); the NASA PCoE repository also lists the direct archive at `https://phm-datasets.s3.amazonaws.com/NASA/4.+Bearings.zip`. Download the ZIP, extract it, and place the extracted `2nd_test` folder under `data/ims/` so timestamp-named files are directly inside `data/ims/2nd_test/`. See [`../README.md`](../README.md). The loader uses the first numeric channel (bearing 1), treats the first 14% as healthy, and writes outputs only after successful processing.

The requested real-versus-simulated comparison, envelope benefit on real data, and transfer test cannot be concluded without measurements. They must not be inferred from the simulator.

## Limitations and next actions

The simulator is hand-designed, uses a single fixed fault frequency, and represents degradation as growing periodic impacts. It may favour the envelope feature and does not model the operating variability or sensor/channel effects of a mine conveyor. The 236 Hz value is treated as the configured target rather than recalculated from detailed bearing geometry. The IMS run is a different bearing/system and its failure timeline is not a conveyor validation. After placing the dataset, run `python3 src/ims_baseline.py`, inspect the channel ordering and generated scores, then update the real-data findings from the saved CSV files.

