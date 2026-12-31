"""Run the SIMULATED bearing + gearbox + motor machine-twin scenario batch."""
from __future__ import annotations

from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "results/mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(ROOT))
from src.components.machine import MachineTwin
from src.registry.registry import Registry

SIMULATED_DURATION_S = 20 * 60
HEALTHY_DURATION_S = 30 * 60
TRIALS_PER_SCENARIO = 20
SCENARIO_ONSET_S = 300
OVERLAP_ONSET_DELTA_S = 2
BEARING_TRANSIENT_DURATION_S = 30
SENSOR_DROPOUT_DURATION_S = 20
SCENARIOS = ("motor_cooling_loss", "gear_chip", "bearing_impact", "two_overlapping_faults", "sensor_dropout",
             "conveyor_jam_motor_overheating", "belt_slip_gearbox_healthy")
HEALTHY_STATES = {"healthy", "recovered"}
FAULT_STATES = {"transient_event", "progressive_degradation", "data_gap"}


class ScenarioComponent:
    """Small Component adapter for scenario messages and existing MachineTwin."""
    def __init__(self, component):
        self.name = component
        self.latest = {"time": 0.0, "component": component, "state": "healthy", "health_index": 0.0,
                       "reason": "SIMULATED healthy scenario baseline."}

    def current_condition(self):
        return dict(self.latest)

    def ingest(self, message):
        self.latest = {"time": message["t"], "component": self.name,
                       "state": message["state"], "health_index": message["health_index"],
                       "reason": message["reason"], "label": "SIMULATED"}
        return self.current_condition()


def _fault_state(scenario, component, t, onset, seed):
    jitter = seed % 13
    event = onset + jitter
    if scenario == "motor_cooling_loss" and component == "motor" and t >= event:
        return "progressive_degradation", min(80.0, 20.0 + (t-event) * .04), "SIMULATED cooling-loss residual"
    if scenario == "gear_chip" and component == "gearbox" and t >= event:
        state = "transient_event" if t < event + 120 else "progressive_degradation"
        return state, 35.0 if state == "transient_event" else 55.0, "SIMULATED chipped-tooth signature"
    if scenario == "bearing_impact" and component == "driven_bearing" and event <= t < event + BEARING_TRANSIENT_DURATION_S:
        return "transient_event", 45.0, "SIMULATED bearing impact"
    if scenario == "two_overlapping_faults":
        if component == "motor" and t >= event:
            return "progressive_degradation", 50.0, "SIMULATED cooling loss in overlap scenario"
        if component == "gearbox" and t >= event + OVERLAP_ONSET_DELTA_S:
            return "progressive_degradation", 50.0, "SIMULATED chip in overlap scenario"
    if scenario == "sensor_dropout" and component == "gearbox" and event <= t < event + SENSOR_DROPOUT_DURATION_S:
        return "data_gap", 0.0, "SIMULATED gearbox sensor dropout burst"
    if scenario == "conveyor_jam_motor_overheating":
        if component == "conveyor" and t >= event:
            return "transient_event", 45.0, "SIMULATED conveyor material jam"
        if component == "motor" and t >= event + 20:
            return "progressive_degradation", 45.0, "SIMULATED motor overheating after conveyor jam"
    if scenario == "belt_slip_gearbox_healthy" and component == "conveyor" and t >= event:
        return "progressive_degradation", 40.0, "SIMULATED belt slip; gearbox remains healthy"
    return "healthy", 0.0, "SIMULATED healthy component"


def run_trial(scenario, seed, duration=SIMULATED_DURATION_S):
    components = [ScenarioComponent(name) for name in ("motor", "gearbox", "driven_bearing", "conveyor")]
    machine = MachineTwin(components)
    records = []; onset = SCENARIO_ONSET_S
    for t in range(duration):
        messages = {}
        for component in components:
            state, health, reason = _fault_state(scenario, component.name, t, onset, seed)
            messages[component.name] = {"t": float(t), "state": state,
                                        "health_index": health, "reason": reason}
        output = machine.ingest(messages)
        record = {"time": t, "machine_state": output["state"], "throughput": output["throughput"],
                  "candidate": (output.get("first_failing_candidate") or {}).get("component") or "inconclusive",
                  "root_cause_chain": " -> ".join(output.get("root_cause_chain", [])),
                  "motor_state": components[0].latest["state"], "gearbox_state": components[1].latest["state"],
                  "bearing_state": components[2].latest["state"], "conveyor_state": components[3].latest["state"],
                  "label": "SIMULATED"}
        records.append(record)
    return records, machine


def _expected(scenario):
    return {"motor_cooling_loss": ("motor", "motor overload or overheating", "gearbox load increase"),
            "gear_chip": ("gearbox", "gear fault", "motor current ripple rise"),
            "bearing_impact": ("driven_bearing", "bearing fault", "neighbouring vibration rise"),
            "two_overlapping_faults": ("inconclusive",),
            "sensor_dropout": ("inconclusive",),
            "conveyor_jam_motor_overheating": ("conveyor", "conveyor fault", "motor current and temperature rise", "gearbox load increase"),
            "belt_slip_gearbox_healthy": ("conveyor", "conveyor fault")}[scenario]


def _measure(scenario, records, seed):
    expected = _expected(scenario)
    after_onset = [row for row in records if row["time"] >= SCENARIO_ONSET_S]
    first = next((row for row in after_onset if row["candidate"] != "inconclusive"), None)
    event_time = SCENARIO_ONSET_S + seed % 13
    peak_time = min(SIMULATED_DURATION_S - 1,
                    event_time + (OVERLAP_ONSET_DELTA_S + 10 if scenario == "two_overlapping_faults" else 10))
    state_at_peak = records[peak_time]
    if expected[0] == "inconclusive":
        first_correct = state_at_peak["candidate"] == "inconclusive" and state_at_peak["machine_state"] == "inconclusive"
        chain_correct = first_correct
        candidate = "inconclusive"
    else:
        first_correct = first is not None and first["candidate"] == expected[0]
        chain_correct = all(part in state_at_peak["root_cause_chain"] for part in expected[1:])
        candidate = first["candidate"] if first else "none"
    return {"scenario": scenario, "seed": seed, "expected_first": expected[0],
            "candidate": candidate, "first_correct": bool(first_correct),
            "chain_correct": bool(chain_correct), "label": "SIMULATED"}


def main():
    output = ROOT / "results/machine"; output.mkdir(parents=True, exist_ok=True)
    trial_rows = []; event_rows = []; transition_rows = []; strips = []
    representative = {}
    for scenario in SCENARIOS:
        for seed in range(TRIALS_PER_SCENARIO):
            records, _machine = run_trial(scenario, seed)
            trial_rows.append(_measure(scenario, records, seed))
            event_rows.extend(_scenario_events(scenario, seed))
            previous = None
            for row in records:
                for component, key in (("motor", "motor_state"), ("gearbox", "gearbox_state"),
                                       ("driven_bearing", "bearing_state"), ("conveyor", "conveyor_state"),
                                       ("machine", "machine_state")):
                    current = row[key]
                    old = previous.get(key) if previous else "healthy"
                    if current != old:
                        transition_rows.append({"scenario": scenario, "seed": seed, "time": row["time"],
                                                "component": component, "from_state": old,
                                                "to_state": current, "label": "SIMULATED"})
                previous = row
            if seed == 0:
                representative[scenario] = records
                strips.extend({"scenario": scenario, **row} for row in records[::5])
    # At least 30 healthy simulated minutes, with no injected component faults.
    healthy_false = 0
    for seed in range(TRIALS_PER_SCENARIO):
        rows, _ = run_trial("healthy", seed, HEALTHY_DURATION_S)
        healthy_false += sum(row["machine_state"] not in HEALTHY_STATES and
                             (index == 0 or rows[index-1]["machine_state"] in HEALTHY_STATES)
                             for index, row in enumerate(rows))
    for row in trial_rows:
        row["false_alarms_per_healthy_hour"] = healthy_false / (TRIALS_PER_SCENARIO * HEALTHY_DURATION_S / 3600.0)
    trials = pd.DataFrame(trial_rows); trials.to_csv(output / "scenarios.csv", index=False)
    pd.DataFrame(event_rows).to_csv(output / "event_log.csv", index=False)
    pd.DataFrame(transition_rows).to_csv(output / "scenario_state_changes.csv", index=False)
    pd.DataFrame(strips).to_csv(output / "component_strips.csv", index=False)
    confusion = pd.crosstab(trials["expected_first"], trials["candidate"], dropna=False)
    confusion.to_csv(output / "confusion.csv")
    _make_figures(representative, trials, confusion)
    _write_registry(representative["motor_cooling_loss"], output)
    print(f"SIMULATED machine scenarios: {len(trials)} trials; healthy false alarms/hr={healthy_false / (TRIALS_PER_SCENARIO * HEALTHY_DURATION_S / 3600.0):.3f}")


def _scenario_events(scenario, seed):
    event_time = SCENARIO_ONSET_S + seed % 13
    events = {
        "motor_cooling_loss": [("motor", event_time, "cooling loss injected")],
        "gear_chip": [("gearbox", event_time, "gear chip injected")],
        "bearing_impact": [("driven_bearing", event_time, "bearing impact injected"),
                           ("driven_bearing", event_time + BEARING_TRANSIENT_DURATION_S, "bearing impact cleared")],
        "two_overlapping_faults": [("motor", event_time, "motor cooling loss injected"),
                                    ("gearbox", event_time + OVERLAP_ONSET_DELTA_S, "gear chip injected")],
        "sensor_dropout": [("gearbox", event_time, "sensor dropout started"),
                           ("gearbox", event_time + SENSOR_DROPOUT_DURATION_S, "sensor dropout ended")],
        "conveyor_jam_motor_overheating": [("conveyor", event_time, "material jam injected"),
                                            ("motor", event_time + 20, "motor overheating propagated")],
        "belt_slip_gearbox_healthy": [("conveyor", event_time, "belt slip injected")],
    }
    return [{"scenario": scenario, "seed": seed, "component": component, "time": time_s,
             "event": event, "label": "SIMULATED"} for component, time_s, event in events[scenario]]


def _make_figures(representative, trials, confusion):
    fig, axes = plt.subplots(len(SCENARIOS), 1, figsize=(11, 12), sharex=True)
    state_codes = {"healthy": 0, "recovered": 0, "transient_event": 1, "progressive_degradation": 2,
                   "data_gap": 3, "inconclusive": 4}
    for ax, scenario in zip(axes, SCENARIOS):
        frame = pd.DataFrame(representative[scenario])
        for column, label in (("motor_state", "motor"), ("gearbox_state", "gearbox"),
                              ("bearing_state", "bearing"), ("conveyor_state", "conveyor"), ("machine_state", "machine")):
            ax.step(frame["time"] / 60, frame[column].map(state_codes), where="post", label=label, linewidth=1)
        ax.plot(frame["time"] / 60, 4 * (1 - frame["throughput"]), color="black", alpha=.55, label="4 x (1-throughput)")
        ax.set_ylabel(scenario.replace("_", "\n")); ax.set_yticks([0, 1, 2, 3, 4])
    axes[0].legend(ncol=5, fontsize=8); axes[-1].set_xlabel("Simulated minutes")
    fig.suptitle("SIMULATED machine scenarios; state and scaled throughput strips", fontfamily="serif")
    fig.tight_layout(); fig.savefig(ROOT / "figures/machine_scenarios.png", dpi=300)
    fig.savefig(ROOT / "figures/machine_scenarios_with_conveyor.png", dpi=300); plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4)); image = ax.imshow(confusion.to_numpy(), cmap="Blues")
    ax.set_xticks(range(len(confusion.columns)), confusion.columns, rotation=30, ha="right")
    ax.set_yticks(range(len(confusion.index)), confusion.index)
    ax.set_xlabel("Candidate component"); ax.set_ylabel("Expected first component")
    for row in range(confusion.shape[0]):
        for col in range(confusion.shape[1]): ax.text(col, row, int(confusion.iloc[row, col]), ha="center", va="center")
    ax.set_title("SIMULATED first-candidate confusion", fontfamily="serif"); fig.colorbar(image, ax=ax)
    fig.tight_layout(); fig.savefig(ROOT / "figures/machine_confusion.png", dpi=300); plt.close(fig)


def _write_registry(records, output):
    registry = Registry(output / "machine_registry.sqlite")
    for component, sensors in (("motor", ["current", "tach", "temp_motor"]),
                               ("gearbox", ["acc_gb_housing", "temp_gb_oil"]),
                               ("driven_bearing", ["acc_driven", "temp_driven"]),
                               ("conveyor", ["belt_speed", "belt_scale", "acc_idler", "temp_idler"]),
                               ("machine", [])):
        registry.register(component, "machine" if component == "machine" else component,
                          sensor_ids=sensors)
    previous = {name: "healthy" for name in ("motor", "gearbox", "driven_bearing", "conveyor", "machine")}
    for row in records:
        for component, key in (("motor", "motor_state"), ("gearbox", "gearbox_state"),
                               ("driven_bearing", "bearing_state"), ("conveyor", "conveyor_state"),
                               ("machine", "machine_state")):
            state = row[key]
            if state != previous[component]:
                registry.update_state(component, row["time"], state, None, "SIMULATED scenario state change", "SIMULATED")
                previous[component] = state
    registry.export_csv(output)
    (output / "registry_final.csv").write_text((output / "final_status.csv").read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    main()
