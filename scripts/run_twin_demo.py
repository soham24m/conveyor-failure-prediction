"""Run the SIMULATED stream, digital twin, and transient-event batch study."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from twin.events import Event, SUPPORTED_EVENTS  # noqa: E402
from twin.stream import MachineSimulator, MESSAGE_PERIOD_S  # noqa: E402
from twin.twin import BearingTwin  # noqa: E402

DEMO_DURATION_S = 1800  # Assumed 30-minute simulated demonstration.
DEMO_EVENTS = [
    Event("impact", 180, 20, 1.0),
    Event("lubrication_loss", 420, 90, 0.8),
    Event("overload", 660, 60, 0.5),
    Event("intermittent_race_fault", 900, 180, 1.0),
]
PROGRESSIVE_START_S = 1200  # Progressive fault begins in the final ten demo minutes.
PROGRESSIVE_SEVERITY = 0.8  # Assumed progressive damage scale for the synthetic example.
BATCH_RUNS_PER_KIND = 20  # Required independent randomized runs per event kind.
SEVERITY_LEVELS = {"low": 0.4, "medium": 0.8, "high": 1.2}  # Assumed dimensionless synthetic severities.
BATCH_DURATION_S = 500  # Long enough to evaluate the 300-second progressive-state rule.
BATCH_EVENT_START_S = 60  # Leave one minute of healthy baseline before the test event.
BATCH_EVENT_DURATION_S = 30  # Assumed transient event duration in the batch experiment.
FIGURE_DPI = 300  # Requested figure export resolution.
RANDOM_SEED = 20261225  # Reproducible seed base for demo and batch runs.
STATE_COLORS = {"healthy": "#74c476", "transient_event": "#fd8d3c",
                "recovered": "#9ecae1", "progressive_degradation": "#de2d26",
                "data_gap": "#756bb1"}


def run_one(duration_s: int, events: list[Event], progressive_start_s: float | None,
            seed: int, progressive_severity: float = PROGRESSIVE_SEVERITY) -> tuple[pd.DataFrame, list[dict]]:
    """Run one synthetic machine stream through a fresh twin."""
    machine = MachineSimulator(duration_s, events=events, progressive_start_s=progressive_start_s,
                               progressive_severity=progressive_severity, seed=seed)
    twin = BearingTwin()
    rows, event_log = [], []
    previous_state = None
    for message in machine.stream():
        condition = twin.ingest(message)
        rows.append({**{key: condition[key] for key in ("time", "rpm", "health_index", "residual", "state", "reason")}, "label":"SIMULATED"})
        if condition["state"] != previous_state:
            event_log.append({"time": message["t"], "state": condition["state"], "reason": condition["reason"], "label":"SIMULATED"})
            previous_state = condition["state"]
    return pd.DataFrame(rows), event_log


def batch_experiment() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Measure detection rate/delay, healthy false alarms, and class confusion."""
    event_kinds = (*SUPPORTED_EVENTS, "progressive_fault")
    metric_rows, confusion_rows = [], []
    for kind_index, kind in enumerate(event_kinds):
        for severity_name, severity in SEVERITY_LEVELS.items():
            delays, detected, false_per_hour, correct = [], 0, [], 0
            for trial in range(BATCH_RUNS_PER_KIND):
                seed = RANDOM_SEED + 1000 * kind_index + 100 * list(SEVERITY_LEVELS).index(severity_name) + trial
                progressive_start = BATCH_EVENT_START_S if kind == "progressive_fault" else None
                events = [] if progressive_start is not None else [Event(kind, BATCH_EVENT_START_S,
                                                                           BATCH_EVENT_DURATION_S, severity)]
                frame, log = run_one(BATCH_DURATION_S, events, progressive_start, seed,
                                     progressive_severity=severity)
                states = frame["state"].to_numpy()
                start_index = int(BATCH_EVENT_START_S / MESSAGE_PERIOD_S)
                elevated_mask = np.isin(states, ["transient_event", "progressive_degradation"])
                elevated = np.flatnonzero(elevated_mask[start_index:])
                was_detected = len(elevated) > 0
                detected += int(was_detected)
                delay = float(elevated[0] * MESSAGE_PERIOD_S) if was_detected else np.nan
                if was_detected: delays.append(delay)
                healthy_states = states[:start_index]
                alarm_begins = np.flatnonzero(np.isin(healthy_states, ["transient_event", "progressive_degradation"]))
                healthy_alerts = sum(index == 0 or healthy_states[index - 1] not in
                                     {"transient_event", "progressive_degradation"} for index in alarm_begins)
                false_per_hour.append(float(healthy_alerts / max(start_index / 3600.0, MESSAGE_PERIOD_S / 3600.0)))
                expected = "progressive_degradation" if kind == "progressive_fault" else "transient_event"
                observed = ("progressive_degradation" if "progressive_degradation" in states[start_index:]
                            else "transient_event" if was_detected else "missed")
                correct += int(observed == expected)
                confusion_rows.append({"true_kind": kind, "severity": severity_name,
                                       "expected_class": expected, "twin_class": observed, "count": 1,
                                       "trial": trial, "label":"SIMULATED"})
            metric_rows.append({"kind": kind, "severity": severity_name, "runs": BATCH_RUNS_PER_KIND,
                                "detection_rate": detected / BATCH_RUNS_PER_KIND,
                                "mean_detection_delay_s": float(np.mean(delays)) if delays else None,
                                "false_alarms_per_healthy_hour": float(np.mean(false_per_hour)),
                                "class_correct_rate": correct / BATCH_RUNS_PER_KIND, "label":"SIMULATED"})
    return pd.DataFrame(metric_rows), pd.DataFrame(confusion_rows)


def make_figures(frame: pd.DataFrame, events: list[Event], out_dir: Path) -> None:
    """Save SIMULATED timeline and class-confusion figures at 300 dpi."""
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif"]})
    fig, axes = plt.subplots(2, 1, figsize=(13, 7), sharex=True,
                             gridspec_kw={"height_ratios": [4, 1]})
    axes[0].plot(frame["time"] / 60, frame["health_index"], color="#2c3e50", lw=1, label="EWMA health index")
    for event in events:
        axes[0].axvspan(event.start_s / 60, event.end_s / 60, alpha=0.18, label=event.kind)
    axes[0].axvspan(PROGRESSIVE_START_S / 60, frame["time"].iloc[-1] / 60,
                    color="#de2d26", alpha=0.12, label="progressive fault (SIMULATED)")
    axes[0].set_ylabel("Health index (standardized residual)")
    axes[0].set_title("SIMULATED running bearing digital twin")
    axes[0].legend(ncol=3, fontsize=8)
    state_codes = {state: index for index, state in enumerate(STATE_COLORS)}
    axes[1].imshow([[state_codes[state] for state in frame["state"]]], aspect="auto", interpolation="nearest",
                   extent=[frame["time"].iloc[0] / 60, frame["time"].iloc[-1] / 60, 0, 1],
                   cmap=plt.matplotlib.colors.ListedColormap(list(STATE_COLORS.values())), vmin=0,
                   vmax=len(STATE_COLORS) - 1)
    axes[1].set_yticks([])
    axes[1].set_xlabel("Simulated time (minutes)")
    axes[1].set_ylabel("Twin state")
    fig.tight_layout()
    fig.savefig(out_dir / "twin_timeline.png", dpi=FIGURE_DPI)
    plt.close(fig)


def main() -> None:
    results_dir = ROOT / "results/twin"
    figures_dir = ROOT / "figures"
    results_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    demo, log = run_one(DEMO_DURATION_S, DEMO_EVENTS, PROGRESSIVE_START_S, RANDOM_SEED)
    pd.DataFrame(log).to_csv(results_dir / "demo_log.csv", index=False)
    ground_truth=MachineSimulator(DEMO_DURATION_S, events=DEMO_EVENTS,
                     progressive_start_s=PROGRESSIVE_START_S).ground_truth_events()
    ground_truth["label"]="SIMULATED"
    ground_truth.to_csv(results_dir / "ground_truth_events.csv", index=False)
    pd.DataFrame({"time": demo["time"], "state": demo["state"], "health_index": demo["health_index"],
                  "label":"SIMULATED"}).to_csv(results_dir / "demo_trace.csv", index=False)
    metrics, confusion = batch_experiment()
    metrics.to_csv(results_dir / "batch_metrics.csv", index=False)
    confusion.to_csv(results_dir / "confusion_trials.csv", index=False)
    confusion_table = pd.crosstab(confusion["expected_class"], confusion["twin_class"])
    confusion_export=confusion_table.copy(); confusion_export["label"]="SIMULATED"
    confusion_export.to_csv(results_dir / "confusion_matrix.csv")
    summary = {"label": "SIMULATED", "demo_duration_s": DEMO_DURATION_S,
               "events": [{"kind": event.kind, "start_s": event.start_s, "end_s": event.end_s,
                           "severity": event.severity} for event in DEMO_EVENTS],
               "progressive_start_s": PROGRESSIVE_START_S,
               "batch_runs_per_kind_per_severity": BATCH_RUNS_PER_KIND,
               "severity_levels": SEVERITY_LEVELS,
               "assumptions": ["signal-level model, not finite-element physics", "fault severity and durations are assumed",
                               "gateway stream is simulated locally; no actual network", "state thresholds are simple assumed rules"]}
    (results_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    make_figures(demo, DEMO_EVENTS, figures_dir)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    values = confusion_table.to_numpy()
    image = ax.imshow(values, cmap="Blues")
    ax.set_xticks(np.arange(len(confusion_table.columns)), labels=confusion_table.columns, rotation=20)
    ax.set_yticks(np.arange(len(confusion_table.index)), labels=confusion_table.index)
    ax.set_xlabel("Twin classification")
    ax.set_ylabel("Expected classification")
    ax.set_title("SIMULATED event-class confusion (20 runs per kind)")
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            ax.text(j, i, str(values[i, j]), ha="center", va="center")
    fig.colorbar(image, ax=ax, label="Number of runs")
    fig.tight_layout()
    fig.savefig(figures_dir / "twin_confusion.png", dpi=FIGURE_DPI)
    plt.close(fig)
    print("SIMULATED twin state by minute:")
    print(demo.iloc[::60][["time", "state", "health_index", "reason"]].to_string(index=False))
    print("\nSIMULATED event log:")
    print(pd.DataFrame(log).to_string(index=False))
    print("\nSIMULATED batch metrics:")
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
