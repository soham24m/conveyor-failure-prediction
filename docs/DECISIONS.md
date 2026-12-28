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
