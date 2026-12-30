"""Fit and evaluate a SIMULATED lumped motor thermal twin."""
from __future__ import annotations

from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "results/mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(ROOT))
from src.motor.thermal import SIMULATED_ALPHA, SIMULATED_BETA, ThermalModel, fit_rmse, fit_thermal_model
from src.motor.twin import MOTOR_BASELINE_MESSAGES, MotorTwin
from src.registry.registry import Registry

SIMULATED_MODEL = ThermalModel(SIMULATED_ALPHA, SIMULATED_BETA)
PROFILE_DURATION_S = 600
FAULT_START_S = 180
OVERLOAD_DURATION_S = 60
FAULT_SEVERITIES = (0.2, 0.4, 0.6)
TRIALS_PER_SEVERITY = 20
TRAIN_PROFILE_SEEDS = (100, 101, 102, 103)
HELDOUT_PROFILE_SEED = 900
HEALTHY_FALSE_ALARM_WINDOW_S = 600
HEALTHY_EVAL_SEED_START = 9000
COOLING_LOSS_FRACTIONS = FAULT_SEVERITIES
OVERLOAD_CURRENT_INCREASES = FAULT_SEVERITIES
SENSOR_FAULT_DURATIONS_S = (10, 30, 60)
MEASUREMENT_NOISE_STD_C = 0.025
CURRENT_NOISE_STD_A = 0.08
BASE_CURRENT_A = 8.0
CURRENT_RIPPLE_A = 0.35
BASE_COOLANT_C = 25.0
BASE_SPEED_RPM = 1500.0
BASE_LOAD_NM = 45.0


def simulated_profile(duration_s=PROFILE_DURATION_S, seed=HELDOUT_PROFILE_SEED,
                      fault=None, severity=0.0, event_start=FAULT_START_S):
    """Build one independent SIMULATED recording with optional injected fault."""
    rng = np.random.default_rng(seed)
    current = np.empty(duration_s); coolant = np.empty(duration_s)
    measured_temperature = np.empty(duration_s); speed = np.empty(duration_s); load = np.empty(duration_s)
    true_temperature = 25.0; stuck_value = None
    messages = []
    for t in range(duration_s):
        phase = 2 * np.pi * t / 180.0
        amps = BASE_CURRENT_A + CURRENT_RIPPLE_A * np.sin(phase) + rng.normal(0, CURRENT_NOISE_STD_A)
        if fault == "overload" and event_start <= t < event_start + OVERLOAD_DURATION_S:
            amps *= 1.0 + severity
        cool = BASE_COOLANT_C + 0.4 * np.sin(2 * np.pi * t / 900.0)
        beta_scale = 1.0 - severity if fault == "cooling_loss" and t >= event_start else 1.0
        temp = float(true_temperature + rng.normal(0, MEASUREMENT_NOISE_STD_C))
        if fault == "stuck_temperature" and t >= event_start:
            if stuck_value is None: stuck_value = temp
            temp = stuck_value
        if fault == "temperature_dropout" and event_start <= t < event_start + int(severity):
            temp_value = None
        else:
            temp_value = temp
        current[t] = amps; coolant[t] = cool; measured_temperature[t] = temp
        speed[t] = BASE_SPEED_RPM + rng.normal(0, 1.0); load[t] = BASE_LOAD_NM + rng.normal(0, 0.3)
        messages.append({"t": float(t), "current": float(amps), "speed": float(speed[t]),
                         "temperature": temp_value, "coolant": float(cool), "load": float(load[t]),
                         "label": "SIMULATED"})
        true_temperature = SIMULATED_MODEL.step(true_temperature, amps, cool, beta_scale=beta_scale)
    return {"current": current, "coolant": coolant, "temperature": measured_temperature,
            "speed": speed, "load": load, "messages": messages, "dt": 1.0,
            "recording_id": f"sim-profile-{seed}", "label": "SIMULATED"}


def _run_twin(model, messages):
    twin = MotorTwin(model); outputs = []
    for msg in messages:
        outputs.append(twin.ingest(msg))
    return outputs


def _fault_metrics(model, fault, severity, seed):
    if fault == "cooling_loss":
        expected = "progressive_degradation"; duration = PROFILE_DURATION_S
    elif fault == "overload":
        expected = "transient_event"; duration = OVERLOAD_DURATION_S
    else:
        expected = "data_gap"; duration = int(severity) if fault == "temperature_dropout" else PROFILE_DURATION_S
    profile = simulated_profile(seed=seed, fault=fault, severity=severity)
    outputs = _run_twin(model, profile["messages"])
    detections = [item for item in outputs[FAULT_START_S:] if item["state"] not in {"healthy", "recovered"}]
    detected = bool(detections)
    delay = float(detections[0]["time"] - FAULT_START_S) if detected else np.nan
    relevant = [item for item in detections if item["state"] == expected]
    return {"detected": detected, "delay_s": delay,
            "correct_class": bool(relevant) if fault in {"cooling_loss", "overload"} else detected,
            "expected": expected, "duration_s": duration}, outputs


def main():
    output = ROOT / "results/motor"; output.mkdir(parents=True, exist_ok=True)
    training = [simulated_profile(seed=seed) for seed in TRAIN_PROFILE_SEEDS]
    model = fit_thermal_model(training)
    heldout = simulated_profile(seed=HELDOUT_PROFILE_SEED)
    rmse = fit_rmse(model, heldout)
    pd.DataFrame([{"label": "SIMULATED", "alpha_fit": model.alpha, "beta_fit": model.beta,
                   "capacity_normalized": model.capacity, "time_constant_s": model.time_constant_s,
                   "baseline_messages": MOTOR_BASELINE_MESSAGES,
                   "heldout_rmse_c": rmse, "train_recordings": len(training),
                   "heldout_recording": heldout["recording_id"]}]).to_csv(output / "fit.csv", index=False)
    false_alarms = 0
    for seed in range(HEALTHY_EVAL_SEED_START, HEALTHY_EVAL_SEED_START + TRIALS_PER_SEVERITY):
        states = [item["state"] for item in _run_twin(model, simulated_profile(seed=seed)["messages"])]
        false_alarms += sum(current not in {"healthy", "recovered"} and previous in {"healthy", "recovered"}
                            for previous, current in zip(states, states[1:]))
    healthy_hours = TRIALS_PER_SEVERITY * HEALTHY_FALSE_ALARM_WINDOW_S / 3600.0
    false_alarm_rate = false_alarms / max(healthy_hours, 1e-12)
    records = []; example_timelines = {}
    for fault in ("cooling_loss", "overload", "stuck_temperature", "temperature_dropout"):
        for severity_index, severity in enumerate(FAULT_SEVERITIES):
            actual_severity = (severity if fault in {"cooling_loss", "overload"}
                              else SENSOR_FAULT_DURATIONS_S[severity_index])
            trials = [_fault_metrics(model, fault, actual_severity, 5000 + severity_index * 100 + seed)
                      for seed in range(TRIALS_PER_SEVERITY)]
            detected = [item for item, _ in trials]
            records.append({"label": "SIMULATED", "fault": fault, "severity": severity,
                            "detection_rate": np.mean([row["detected"] for row in detected]),
                            "mean_delay_s": float(np.nanmean([row["delay_s"] for row in detected])) if any(row["detected"] for row in detected) else np.nan,
                            "false_alarms_per_healthy_hour": false_alarm_rate,
                            "correct_label_rate": np.mean([row["correct_class"] for row in detected]),
                            "missed": int(TRIALS_PER_SEVERITY - sum(row["detected"] for row in detected)),
                            "expected_label": detected[0]["expected"]})
            if severity_index == 1:
                example_timelines[fault], _ = trials[0]
                example_timelines[f"outputs_{fault}"] = trials[0][1]
    pd.DataFrame(records).to_csv(output / "metrics.csv", index=False)
    # Register a motor twin against the configured motor current, tachometer, and temperature sensors.
    registry = Registry(output / "registry.sqlite")
    registry.register("motor", "motor", "test_rig", ["current", "tach", "temp_motor"],
                      ["overload", "cooling_loss", "sensor_fault"], MotorTwin(model))
    for row in heldout["messages"]:
        condition = registry.twin_by_component["motor"].ingest(row)
        registry.update_state("motor", row["t"], condition["state"], condition["health_index"],
                              condition["reason"], "SIMULATED")
    registry.export_csv(output)
    _plot_fit(model, heldout)
    _plot_timeline(example_timelines)
    print(f"SIMULATED held-out thermal RMSE: {rmse:.4f} degC; output {output}")


def _plot_fit(model, profile):
    predicted = model.predict(profile["current"], profile["coolant"], profile["temperature"][0])
    fig, ax = plt.subplots(figsize=(9, 4)); ax.plot(profile["temperature"], label="measured SIMULATED")
    ax.plot(predicted, label="thermal model prediction", alpha=.8)
    ax.set_xlabel("Time (s)"); ax.set_ylabel("Winding temperature (degC)")
    ax.set_title("SIMULATED motor thermal fit on held-out profile", fontfamily="serif"); ax.legend()
    fig.tight_layout(); fig.savefig(ROOT / "figures/motor_fit.png", dpi=300); plt.close(fig)


def _plot_timeline(examples):
    fig, axes = plt.subplots(4, 1, figsize=(10, 8), sharex=True)
    for ax, fault in zip(axes, ("cooling_loss", "overload", "stuck_temperature", "temperature_dropout")):
        outputs = examples.get(f"outputs_{fault}", [])
        if outputs:
            ax.plot([item["time"] for item in outputs], [item.get("smoothed_residual", np.nan) for item in outputs])
            ax.axvline(FAULT_START_S, color="tab:red", linestyle="--")
        ax.set_ylabel("residual C"); ax.set_title(f"SIMULATED {fault}", fontfamily="serif")
    axes[-1].set_xlabel("Time (s)"); fig.tight_layout()
    fig.savefig(ROOT / "figures/motor_twin_timeline.png", dpi=300); plt.close(fig)


if __name__ == "__main__":
    main()
