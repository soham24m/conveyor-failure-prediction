# Motor dataset

## Dataset decision

**No real motor dataset was downloaded or used.** Kaggle search results included
motor-temperature analysis notebooks, but the accessible material did not
establish a small, downloadable time-series dataset with the required current,
speed, coolant/ambient temperature, and winding-temperature columns plus a
recording-level split. Kaggle CLI/authentication is unavailable in this
environment; no access limits were bypassed. The motor fit and fault tests are
therefore **SIMULATED**.

| Requested item | Value |
|---|---|
| Dataset name | None selected for model fitting |
| URL | None; no candidate met the documented/downloadable requirements |
| Size / license | Not applicable |
| Motor signals | Simulated current (A), speed (rpm), load (Nm), coolant temperature (degC), winding temperature (degC) |
| Real-data result | Not run: data unavailable |

## SIMULATED profile and split

The simulator generates separate whole profiles. Four profiles train the
thermal coefficients; a separate profile is held out for fit RMSE. Fault
injection is then applied only to held-out-style profiles. The stream uses one
sample per simulated second. Current, coolant, load, and temperature values are
assumptions in `scripts/run_motor_twin.py`, not measured motor specifications.

The normalized model fits `alpha = a/C` and `beta = b/C`. Absolute heat
capacity and coefficients cannot be separated from temperature/current alone,
so capacity is fixed to the explicit normalized value C=1. This is a small
first-order teaching model, not a calibrated motor digital twin.
