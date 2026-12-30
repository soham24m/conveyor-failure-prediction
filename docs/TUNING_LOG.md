# Tuning log

| Date | Component | Named parameter | Value | Basis | Status |
|---|---|---|---:|---|---|
| 2026-12-30 | Real gearbox loader | `DEFAULT_WINDOW_S` | 1.0 s | Requested default; dataset natural segment unavailable until `readme2.docx` is read | Not tuned |
| 2026-12-30 | Real gearbox analysis | `HEALTHY_SCORE_QUANTILE` | 0.95 | Explicit baseline quantile for cold-start detector thresholds | Provisional, real data not run |
| 2026-12-30 | Motor twin | recorded in `src/motor/thermal.py` | see constants | Values are simulation assumptions, not physical calibration | SIMULATED |
| 2026-12-30 | Motor fit | `MOTOR_BASELINE_MESSAGES` | 60 | First minute used for thermal residual and current baseline | SIMULATED/provisional |
| 2026-12-30 | Motor detection | `MOTOR_CUSUM_THRESHOLD` | 150.0 | Raised from 14 after 20 separate healthy SIMULATED profiles produced 18 transitions to alarm; threshold 150 produced 0 on those tuning profiles and detected all 5 weak-cooling trial probes. Separate evaluation profiles use seeds 9000–9019. | SIMULATED/provisional |
| 2026-12-30 | Motor hysteresis | `MOTOR_CLEAR_CUSUM_THRESHOLD`, `MOTOR_CLEAR_RESIDUAL_Z`, `MOTOR_CLEAR_MESSAGES` | 2.0, 0.5, 5 | Require five consecutive low-residual messages and a low CUSUM before reporting recovery | SIMULATED/provisional |
