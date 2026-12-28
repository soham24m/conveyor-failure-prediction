# Day 12 summary tables

All simulation rows are labelled SIMULATED. Sensor specifications are assumed, not manufacturer values.

## Sensor catalogue
| Component | Sensor | Quantity | Rate | Unit | Location |
|---|---|---|---:|---|---|
| motor | acc_motor | vibration acceleration | 20000 Hz | m/s^2 | motor housing |
| gearbox | acc_gb_housing | vibration acceleration | 20000 Hz | m/s^2 | gearbox housing near gear mesh |
| gb_input_bearing | acc_gb_input | vibration acceleration | 20000 Hz | m/s^2 | gearbox input bearing housing |
| gb_output_bearing | acc_gb_output | vibration acceleration | 20000 Hz | m/s^2 | gearbox output bearing housing |
| driven_bearing | acc_driven | vibration acceleration | 20000 Hz | m/s^2 | driven shaft bearing housing |
| motor | tach | speed | 10 Hz | rpm | motor shaft |
| motor | current | current | 10000 Hz | A | motor phase lead |
| motor | temp_motor | temperature | 1 Hz | degC | motor housing |
| gearbox | temp_gb_oil | temperature | 1 Hz | degC | gearbox oil sump |
| gb_input_bearing | temp_gb_input | temperature | 1 Hz | degC | input bearing housing |
| gb_output_bearing | temp_gb_output | temperature | 1 Hz | degC | output bearing housing |
| driven_bearing | temp_driven | temperature | 1 Hz | degC | driven bearing housing |
| driven_shaft | load | torque | 10 Hz | Nm | driven shaft coupling |

## Data volume and compute
| stage | median_s | p95_s | label |
|---|---|---|---|
| bearing_feature_extraction_median_s | 0.001534041999548208 | 0.001757212500524474 | MEASURED |
| twin_step_median_s | 1.5745850032544694e-05 | 1.7699374984658787e-05 | MEASURED |
| gearbox_twin_step_median_s | 0.0006369789989548735 | 0.0006897122018926893 | MEASURED |
| whole_rig_3_bearings_gearbox_motor_feature_path | 0.008672613611110542 | nan | MEASURED per SIMULATED second |
| estimated_rigs_realtime | 115.3054943804822 | nan | ESTIMATE |

## Raw-fed versus feature-fed
| path | detection_rate | delay_s | false_alarms_per_healthy_hour |
|---|---|---|---|
| raw-fed | 1.0 | 0 | 0.0 |
| feature-fed | 1.0 | 0 | 0.0 |

## Sensor ablation matrix
| fault | sensor_subset | detection_rate | mean_delay_s | correct_cause_rate |
|---|---|---|---|---|
| impact | accelerometer only | 0.55 | 1.0 | 0.55 |
| impact | accelerometer + temperature | 0.55 | 1.0 | 0.55 |
| impact | accelerometer + temperature + motor current | 0.55 | 1.0 | 0.55 |
| impact | accelerometer + temperature + motor current + tachometer | 0.55 | 1.0 | 0.55 |
| lubrication_loss | accelerometer only | 1.0 | 1.0 | 1.0 |
| lubrication_loss | accelerometer + temperature | 1.0 | 1.0 | 1.0 |
| lubrication_loss | accelerometer + temperature + motor current | 1.0 | 1.0 | 1.0 |
| lubrication_loss | accelerometer + temperature + motor current + tachometer | 1.0 | 1.0 | 1.0 |
| overload | accelerometer only | 0.95 | 1.0 | 0.95 |
| overload | accelerometer + temperature | 0.95 | 1.0 | 0.95 |
| overload | accelerometer + temperature + motor current | 1.0 | 1.0 | 1.0 |
| overload | accelerometer + temperature + motor current + tachometer | 1.0 | 1.0 | 1.0 |
| outer_race | accelerometer only | 1.0 | 1.0 | 1.0 |
| outer_race | accelerometer + temperature | 1.0 | 1.0 | 1.0 |
| outer_race | accelerometer + temperature + motor current | 1.0 | 1.0 | 1.0 |
| outer_race | accelerometer + temperature + motor current + tachometer | 1.0 | 1.0 | 1.0 |
| inner_race | accelerometer only | 1.0 | 1.0 | 1.0 |
| inner_race | accelerometer + temperature | 1.0 | 1.0 | 1.0 |
| inner_race | accelerometer + temperature + motor current | 1.0 | 1.0 | 1.0 |
| inner_race | accelerometer + temperature + motor current + tachometer | 1.0 | 1.0 | 1.0 |
| gear_chip | accelerometer only | 1.0 | 1.0 | 1.0 |
| gear_chip | accelerometer + temperature | 1.0 | 1.0 | 1.0 |
| gear_chip | accelerometer + temperature + motor current | 1.0 | 1.0 | 1.0 |
| gear_chip | accelerometer + temperature + motor current + tachometer | 1.0 | 1.0 | 1.0 |
| gear_wear | accelerometer only | 0.55 | 1.0 | 0.55 |
| gear_wear | accelerometer + temperature | 0.55 | 1.0 | 0.55 |
| gear_wear | accelerometer + temperature + motor current | 0.55 | 1.0 | 0.55 |
| gear_wear | accelerometer + temperature + motor current + tachometer | 0.95 | 1.0 | 0.95 |
| accelerometer_dropout | accelerometer only | 1.0 | 1.0 | 0.0 |
| accelerometer_dropout | accelerometer + temperature | 1.0 | 1.0 | 0.0 |
| accelerometer_dropout | accelerometer + temperature + motor current | 1.0 | 1.0 | 0.0 |
| accelerometer_dropout | accelerometer + temperature + motor current + tachometer | 1.0 | 1.0 | 0.0 |

## Cascade batch
| seed | candidate | injected_first | correct |
|---|---|---|---|
| 0 | gearbox | gearbox | True |
| 1 | gearbox | gearbox | True |
| 2 | gearbox | gearbox | True |
| 3 | gearbox | gearbox | True |
| 4 | gearbox | gearbox | True |
| 5 | gearbox | gearbox | True |
| 6 | gearbox | gearbox | True |
| 7 | gearbox | gearbox | True |
| 8 | gearbox | gearbox | True |
| 9 | gearbox | gearbox | True |
| 10 | gearbox | gearbox | True |
| 11 | gearbox | gearbox | True |
| 12 | gearbox | gearbox | True |
| 13 | gearbox | gearbox | True |
| 14 | gearbox | gearbox | True |
| 15 | gearbox | gearbox | True |
| 16 | gearbox | gearbox | True |
| 17 | gearbox | gearbox | True |
| 18 | gearbox | gearbox | True |
| 19 | gearbox | gearbox | True |
