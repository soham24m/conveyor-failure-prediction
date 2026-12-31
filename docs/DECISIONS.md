# Day 12 implementation decisions

- Used the catalogue values in `config/sensors.yaml` as assumed typical values;
  they are not claims about a vendor sensor.
- Chose an RPM-value tachometer at 10 Hz and float32 for volume calculations.
- Used 2 ms jitter and 5 ms gateway clock offset as named simulation assumptions.
- Kept the existing BearingTwin residual and CUSUM detector. Edge messages carry
  its six inputs so raw-fed and feature-fed updates share the same state logic.
  FeatureMessage carries the speed and normalized load used for the baseline
  adjustment. Bearing feature timings are measured as one joint vector because
  the shared transform computes several values together.
- Defined FM4 as Pearson kurtosis of the difference between per-revolution traces
  and their time-synchronous average. Defined sideband level factor as summed
  shaft-spaced sideband amplitude divided by mesh amplitude.
- Assumed 24 gear teeth, 120 s thermal time constant, 1.0 nominal throughput,
  minimum component capacity aggregation, and the values/delays in machine.yaml.
- Marked the dependency-root result CANDIDATE. The graph and channel propagation
  do not establish a physical causal diagnosis.
- Computed features-only volume as six float32 values per second for each
  accelerometer and one float32 value per second for each scalar channel.
- Sensor ablation auxiliary temperature/current rules are simple assumed
  simulator rules; they are not fitted to real sensors. Tachometer ablation
  uses a simple low-frequency vibration peak estimate.
- The 20-seed cascade batch uses each existing twin on shortened isolated event
  snippets, then offsets detections by scenario event start times. It measures
  detection ordering under those simulated event windows, not field performance.
- Kept the Day 10 batch's one-minute healthy prefix. Its false-alarm-per-hour
  estimates vary widely for some severities, so the separate 30-minute healthy
  experiment is the reportable false-alarm check and is shown alongside it.
- Whole-rig compute timing covers three BearingTwin streams, one GearTwin stream,
  and motor accelerometer feature extraction. Scalar channel capture/validation
  and SQLite persistence are not included in that real-time factor.
- Timing outputs state the current platform string and are run-specific. Rig
  count is a direct reciprocal estimate, not a benchmark claim.

## Day 13 decisions

- Selected the Kaggle PHM 2009 gearbox mirror because its page reports a 394.96 MB download and gearbox vibration/tachometer content. Its license is listed as Unknown, so redistribution is not assumed.
- Did not download data because the Kaggle CLI and authenticated session are unavailable. No credentials were inspected or access restrictions bypassed.
- Required a local `data/gearbox/metadata.csv` mapping from the dataset documentation. Sampling rate, condition, load, and sensor channel are not guessed from run filenames.
- Used one-second non-overlapping windows. If verified shaft speed or tooth count is not in the metadata, the feature extractor estimates dominant shaft and mesh peaks from the window spectrum and records that method. FM4 is unavailable when too few revolutions fit in a window.
- Kept the existing Isolation Forest and Mahalanobis detectors. The cold-start threshold is the 95th percentile of training scores from up to three healthy training recordings; all splits are by recording.
- Marked every real-data result not run while the required data and manifest are unavailable. Existing simulated data is used only for an explicitly SIMULATED feature direction/ratio table.

## Day 14 and machine decisions

- Motor input uses one SIMULATED sample per second: current, speed, load, coolant, and winding temperature. Four independent profiles fit the model; a separate fifth profile measures held-out error.
- Absolute thermal capacity cannot be estimated separately from heating/cooling coefficients with only current and temperature. The model sets normalized `C=1` and estimates `a/C` and `b/C` by least squares.
- Thermal residual CUSUM was tuned on 20 healthy SIMULATED profiles. Threshold 14 produced 18 transitions to alarm; threshold 150 produced zero in that tuning batch and detected all five weak cooling-loss probes. A separate 20-profile set is used for the reportable false-alarm rate. This is still only simulator tuning.
- Motor fault severities are cooling reductions 20/40/60%, current increases 20/40/60% for 60 seconds, and temperature stuck/dropout spans of 10/30/60 seconds. Sensor faults are scored as data-gap detection, not transient/progressive classification.
- The machine graph uses named assumed gain/delay values in `config/machine.yaml`. It does not fabricate target-component sensor readings; it reports delayed coupling effects, a throughput estimate, and a CANDIDATE chain.
- Overlapping first-fault onsets within five seconds and any active data gap make the machine result inconclusive. This deliberately favors abstention over choosing a source from weak evidence.
- Machine throughput is the minimum estimated component capacity. Health-to-capacity mapping is a demonstration rule, not measured production throughput.
- Maintenance thresholds in `src/components/decision.py` are rule-based demo values and are explicitly marked unvalidated.
# Day 15 GUI and conveyor decisions

- Started branch `day15-gui` from `day13-14-gearbox-motor` in an isolated `/private/tmp` worktree to preserve the existing dirty checkout.
- Used FastAPI, Uvicorn, WebSockets, static HTML and locally bundled Plotly.js because those packages were installed and support two separate offline localhost processes.
- Kept simulator fault truth out of the `/stream` frame; `/truth` is a separate route and the twin requests it only after the evaluation overlay is enabled.
- Encoded raw accelerometer windows as base64 float32. Feature mode calls the existing shared bearing and gearbox feature functions.
- Used a one-second outer sensor-message cadence; edge feature computation is CPU-bound, so high time scales may fall behind in raw mode.
- Conveyor drive geometry and throughput scale are assumed constants; the twin uses named feature thresholds and emits candidate causes.
- Skipped screenshots because Playwright is unavailable in the current environment.
