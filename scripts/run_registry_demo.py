"""Run the SIMULATED 30-minute full-rig registry demo and export its records."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.registry.registry import Registry
from src.twin.stream import MachineSimulator
from src.twin.events import Event
from src.twin.twin import BearingTwin
from src.gearbox.simulator import GearSimulator, GearEvent
from src.gearbox.twin import GearTwin

DURATION_S = 1800  # SIMULATED duration required by the task.
PRINT_PERIOD_S = 300


def main():
    Path("results/registry").mkdir(parents=True, exist_ok=True); Path("results/sensing").mkdir(parents=True, exist_ok=True); Path("figures").mkdir(exist_ok=True)
    db_path=Path("results/registry/registry.sqlite")
    if db_path.exists(): db_path.unlink()  # Make this demo's exported history reproducible.
    registry = Registry()
    bearing = BearingTwin(); gear = GearTwin()
    registry.register("test_rig", "machine", sensor_ids=[])
    registry.register("motor", "motor", "test_rig", ["acc_motor", "tach", "current", "temp_motor"], ["overload"])
    registry.register("gearbox", "gearbox", "test_rig", ["acc_gb_housing", "temp_gb_oil"], ["tooth_crack_or_chip", "wear"], gear)
    registry.register("gb_input_bearing", "bearing", "gearbox", ["acc_gb_input", "temp_gb_input"], ["outer_race", "inner_race", "roller"])
    registry.register("gb_output_bearing", "bearing", "gearbox", ["acc_gb_output", "temp_gb_output"], ["outer_race", "inner_race", "roller"])
    registry.register("gear_pair", "gear pair", "gearbox", ["acc_gb_housing"], ["tooth_crack_or_chip", "wear"], gear)
    registry.register("driven_bearing", "bearing", "test_rig", ["acc_driven", "temp_driven", "load"],
                      ["impact", "lubrication_loss", "overload", "outer_race", "inner_race"], bearing)
    bevents = [Event("impact", 300, 15, 2.0), Event("lubrication_loss", 1000, 200, 1.0)]
    bs = iter(MachineSimulator(DURATION_S, events=bevents, seed=91).stream())
    gs = iter(GearSimulator(DURATION_S, events=[GearEvent("tooth_crack_or_chip", 600, 180, 1.2)], seed=92).stream())
    dataq = []; print("SIMULATED registry status at 5-minute intervals")
    for t in range(DURATION_S):
        bm, gm = next(bs), next(gs)
        registry.route(type("Message", (), {"sensor_id":"acc_driven", "t_start":bm["t"], "samples":bm["samples"]})())
        registry.route(type("Message", (), {"sensor_id":"acc_gb_housing", "t_start":gm["t"], "samples":gm["samples"]})())
        for sid in registry.sensor_to_component:
            dropout = sid == "temp_gb_oil" and 1030 <= t < 1060
            dataq.append({"time":t, "sensor_id":sid, "completeness":0 if dropout else 1,
                          "gaps":int(dropout), "clipped":0, "label":"SIMULATED"})
            if t % 60 == 0: registry.record_health(t, sid, 0 if dropout else 1, ["dropout"] if dropout else [])
        if t in (300, 600, 1000):
            kind, cid = (("impact", "driven_bearing") if t == 300 else
                         (("tooth_crack_or_chip", "gearbox") if t == 600 else ("lubrication_loss", "driven_bearing")))
            registry.record_event(t, t+(15 if t==300 else 180 if t==600 else 200), kind,cid,1.0,"injected",
                                  ["acc_driven" if cid=="driven_bearing" else "acc_gb_housing"],
                                  ["rms","envelope_energy","gmf","sideband"])
        if t % PRINT_PERIOD_S == 0:
            print(t, [(x["component"],x["state"]) for x in registry.status()])
    registry.export_csv()
    pd.DataFrame(dataq).to_csv("results/sensing/data_quality_demo.csv", index=False)
    status = pd.DataFrame(registry.status()); status.to_csv("results/registry/final_status.csv", index=False)
    changes = pd.read_csv("results/registry/state_changes.csv")
    fig, ax = plt.subplots(figsize=(11,4)); components = ["driven_bearing","gearbox"]
    for i,cid in enumerate(components):
        hist = changes[changes.component == cid] if not changes.empty else pd.DataFrame()
        if not hist.empty:
            ax.scatter(hist.time/60, [i]*len(hist), marker="s", label=cid)
    ax.axvspan(1030/60,1060/60,color="red",alpha=.2,label="SIMULATED oil temperature dropout")
    ax.set(yticks=range(len(components)), yticklabels=components, xlabel="SIMULATED time (minutes)", title="SIMULATED registry events and sensor dropout")
    ax.legend(); fig.tight_layout(); fig.savefig("figures/registry_timeline.png", dpi=300); plt.close(fig)
    print("Final registry status"); print(status[["component","state","health_index","last_time","completeness","active_event"]].to_string(index=False))


if __name__ == "__main__": main()
