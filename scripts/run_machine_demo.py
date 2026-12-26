"""Run SIMULATED bearing and gearbox component twins as a machine-level stub."""
from __future__ import annotations

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from components.machine import MachineTwin  # noqa: E402
from gearbox.simulator import GearEvent, GearSimulator  # noqa: E402
from gearbox.twin import GearTwin  # noqa: E402
from twin.events import Event  # noqa: E402
from twin.stream import MachineSimulator  # noqa: E402
from twin.twin import BearingTwin  # noqa: E402

DEMO_DURATION_S = 1200  # Requested 20-minute synthetic machine run.
BEARING_IMPACT_START_S = 300  # Bearing impact starts at minute five.
GEAR_CHIP_START_S = 600  # Gear chip starts at minute ten.
BEARING_IMPACT_DURATION_S = 30  # Assumed short impact duration.
GEAR_CHIP_DURATION_S = 600  # Gear chip remains active through the end of the demo.
EVENT_SEVERITY = 1.0  # Assumed severity for both demo faults.
RANDOM_SEED = 20261226  # Reproducible seed for both simulated components.
FIGURE_DPI = 300  # Readable exported figure resolution.


def main() -> None:
    bearing = BearingTwin()
    gear = GearTwin()
    machine = MachineTwin([bearing, gear])
    bearing_machine = MachineSimulator(DEMO_DURATION_S,
        events=[Event("impact", BEARING_IMPACT_START_S, BEARING_IMPACT_DURATION_S, EVENT_SEVERITY)],
        seed=RANDOM_SEED)
    gear_machine = GearSimulator(DEMO_DURATION_S,
        events=[GearEvent("tooth_crack_or_chip", GEAR_CHIP_START_S, GEAR_CHIP_DURATION_S, EVENT_SEVERITY)],
        seed=RANDOM_SEED + 1)
    gear_truth = gear_machine.ground_truth_events()
    out = ROOT / "results/machine"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"kind": "impact", "start_s": BEARING_IMPACT_START_S,
                   "end_s": BEARING_IMPACT_START_S + BEARING_IMPACT_DURATION_S,
                   "severity": EVENT_SEVERITY, "label": "SIMULATED", "component": "bearing"},
                  *[{**row, "component": "gearbox"} for row in gear_truth]]).to_csv(
                      ROOT / "results/machine/ground_truth_events.csv", index=False)
    bearing_stream = iter(bearing_machine.stream())
    gear_stream = iter(gear_machine.stream())
    trace, log = [], []
    previous = None
    for second in range(DEMO_DURATION_S):
        condition = machine.ingest({"bearing": next(bearing_stream), "gearbox": next(gear_stream)})
        bearing_condition = bearing.current_condition()
        gear_condition = gear.current_condition()
        trace.append({"time": second, "bearing_state": bearing_condition["state"],
                      "gearbox_state": gear_condition["state"], "machine_state": condition["state"],
                      "bearing_health_index": bearing_condition["health_index"],
                      "gearbox_health_index": gear_condition["health_index"], "label": "SIMULATED"})
        if condition["state"] != previous:
            log.append({"time": second, "state": condition["state"],
                        "components_not_healthy": condition["components_not_healthy"],
                        "reason": condition["reason"], "label": "SIMULATED"})
            previous = condition["state"]
    frame = pd.DataFrame(trace)
    frame.to_csv(out / "demo_trace.csv", index=False)
    pd.DataFrame(log).to_csv(out / "demo_log.csv", index=False)
    make_figure(frame, ROOT / "figures/machine_timeline.png")
    print("SIMULATED machine condition by minute")
    print(frame.iloc[::60][["time", "bearing_state", "gearbox_state", "machine_state"]].to_string(index=False))
    print("\nSIMULATED machine state-change log")
    print(pd.DataFrame(log).to_string(index=False))


def make_figure(frame: pd.DataFrame, path: Path) -> None:
    """Plot two component state strips and the machine state strip below."""
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif"]})
    state_names = ("healthy", "recovered", "data_gap", "transient_event", "progressive_degradation")
    colors = ("#74c476", "#9ecae1", "#756bb1", "#fd8d3c", "#de2d26")
    code = {name: idx for idx, name in enumerate(state_names)}
    fig, axes = plt.subplots(3, 1, figsize=(12, 5), sharex=True)
    for axis, column, label in zip(axes, ("bearing_state", "gearbox_state", "machine_state"),
                                   ("Bearing", "Gearbox", "Machine")):
        axis.imshow([[code[state] for state in frame[column]]], aspect="auto", interpolation="nearest",
                    extent=[0, frame["time"].iloc[-1] / 60, 0, 1],
                    cmap=plt.matplotlib.colors.ListedColormap(colors), vmin=0, vmax=len(colors) - 1)
        axis.set_yticks([])
        axis.set_ylabel(label)
    axes[-1].set_xlabel("SIMULATED time (minutes)")
    handles = [plt.Line2D([0], [0], color=color, lw=8, label=name) for name, color in zip(state_names, colors)]
    fig.legend(handles=handles, loc="upper center", ncol=len(state_names), fontsize=8)
    fig.suptitle("SIMULATED machine twin: bearing and gearbox")
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=FIGURE_DPI)
    plt.close(fig)


if __name__ == "__main__":
    main()
