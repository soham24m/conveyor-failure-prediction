# Component inventory

SIMULATED inventory and assumed test rig layout.

| Component | Type | Parent | Sensors | Expected failure modes | Twin |
|---|---|---|---|---|---|
| test_rig | machine | — | — | — | MachineTwin |
| motor | motor | test_rig | acc_motor, tach, current, temp_motor | overload | none (tracked only) |
| gearbox | gearbox | test_rig | acc_gb_housing, temp_gb_oil | tooth_crack_or_chip, wear | GearTwin |
| gear_pair | gear pair | gearbox | acc_gb_housing (shared housing sensor) | tooth_crack_or_chip, wear | GearTwin |
| gb_input_bearing | bearing | gearbox | acc_gb_input, temp_gb_input | outer_race, inner_race, roller | BearingTwin |
| gb_output_bearing | bearing | gearbox | acc_gb_output, temp_gb_output | outer_race, inner_race, roller | BearingTwin |
| driven_bearing | bearing | test_rig | acc_driven, temp_driven, load | impact, lubrication_loss, overload, outer_race, inner_race | BearingTwin |
