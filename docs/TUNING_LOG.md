# Tuning log

| Date | Component | Named parameter | Value | Basis | Status |
|---|---|---|---:|---|---|
| 2026-12-30 | Real gearbox loader | `DEFAULT_WINDOW_S` | 1.0 s | Requested default; dataset natural segment unavailable until `readme2.docx` is read | Not tuned |
| 2026-12-30 | Real gearbox analysis | `HEALTHY_SCORE_QUANTILE` | 0.95 | Explicit baseline quantile for cold-start detector thresholds | Provisional, real data not run |
| 2026-12-30 | Motor twin | recorded in `src/motor/thermal.py` | see constants | Values are simulation assumptions, not physical calibration | SIMULATED |
