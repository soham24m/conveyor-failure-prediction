# Code explained in simple words

## What it does

This project reads short vibration snapshots, turns each snapshot into eleven
numbers, learns what the beginning of a run looks like, and raises an alarm
when later snapshots stay unusual for five checks. A separate simple RUL
calculation extends the score trend to a failure level supplied by a reference
run. Simulated results are marked `SIMULATED`; IMS measurements are `REAL`.

## Files and run order

1. `src/data/loader.py` reads timestamp-named tab-separated files, checks row
   and column counts, and can report time gaps and bad files.
2. `src/data/simulator.py` makes deterministic artificial signals for teaching
   and software checks. It is not evidence about real bearings.
3. `src/features/bearing.py` calculates five time-domain values, four band
   levels, and two envelope peak-to-local-median ratios around BPFO and BPFI.
4. `src/detection/models.py` fits a scaler and Ledoit-Wolf covariance to nine
   general features. Those nine are RMS, peak, kurtosis, skewness, crest
   factor, and four band levels. The two targeted envelope ratios are excluded
   to avoid letting defect-specific peaks dominate the general novelty score.
   Squared Mahalanobis distance measures how far a snapshot sits from the
   baseline cloud. The threshold is baseline mean plus three standard
   deviations; five consecutive exceedances trigger the alarm.
5. `src/rul/estimate.py` smooths the score, fits a line from the alarm, and
   estimates hours to a reference failure level. This estimate is only useful
   if the score rises roughly linearly and a defensible reference level exists.
6. `scripts/run_simulated.py` exercises the pipeline and writes explicitly
   simulated output. `scripts/inspect_ims.py` inventories the three IMS runs.
7. `tests/test_pipeline.py` checks feature count, loader ordering, alarm logic,
   RUL output, and the Mahalanobis score shape.
8. `src/common.py`, `src/ims_baseline.py`, `src/sim_experiment.py`, and
   `src/create_day4_proof.py` are the earlier Day 4/5 implementation. Its six
   features and three-check alarm are different, so its numbers do not
   reproduce the new 11-feature, five-check pipeline.

## Commands

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q
python3 scripts/run_simulated.py
python3 scripts/inspect_ims.py
```

The IMS inspection command needs the raw folders described in `data/README.md`.
