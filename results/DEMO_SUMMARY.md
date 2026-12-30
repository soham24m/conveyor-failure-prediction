# Demo summary

All source labels are reported as stored in the output CSVs.

## Gearbox real data

Real gearbox metrics are not run because the Kaggle files and verified metadata manifest are absent.
See `docs/KAGGLE_SETUP.md`.

## Motor twin (SIMULATED)

Held-out thermal RMSE: 0.0441 degC across 4 training recordings.

| Fault | Severity | Detection | Delay (s) | False alarms/hr | Correct label |
|---|---:|---:|---:|---:|---:|
| cooling_loss | 0.2 | 100% | 126.60 | 0.00 | 100% |
| cooling_loss | 0.4 | 100% | 82.70 | 0.00 | 100% |
| cooling_loss | 0.6 | 100% | 65.30 | 0.00 | 100% |
| overload | 0.2 | 100% | 0.15 | 0.00 | 100% |
| overload | 0.4 | 100% | 0.00 | 0.00 | 100% |
| overload | 0.6 | 100% | 0.00 | 0.00 | 100% |
| stuck_temperature | 0.2 | 100% | 9.00 | 0.00 | 100% |
| stuck_temperature | 0.4 | 100% | 9.00 | 0.00 | 100% |
| stuck_temperature | 0.6 | 100% | 9.00 | 0.00 | 100% |
| temperature_dropout | 0.2 | 100% | 0.00 | 0.00 | 100% |
| temperature_dropout | 0.4 | 100% | 0.00 | 0.00 | 100% |
| temperature_dropout | 0.6 | 100% | 0.00 | 0.00 | 100% |

## Machine scenarios (SIMULATED)

| Scenario | Candidate/inconclusive correct | Chain correct | False alarms/hr |
|---|---:|---:|---:|
| bearing_impact | 100% | 100% | 0.00 |
| gear_chip | 100% | 100% | 0.00 |
| motor_cooling_loss | 100% | 100% | 0.00 |
| sensor_dropout | 100% | 100% | 0.00 |
| two_overlapping_faults | 100% | 100% | 0.00 |

## Limitations

- The gearbox real-data path is skipped until dataset documentation is transcribed into the local manifest.
- Motor profiles and all machine scenarios are SIMULATED; fit and scenario rates do not validate a physical asset.
- Machine graph and throughput are assumptions; root cause is a CANDIDATE.
