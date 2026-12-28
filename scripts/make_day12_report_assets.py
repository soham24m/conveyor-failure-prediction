"""Generate the Day 12 system diagram, inventory, and compact result tables."""
from pathlib import Path
import yaml
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


def main():
    Path("docs").mkdir(exist_ok=True); Path("figures").mkdir(exist_ok=True); Path("results").mkdir(exist_ok=True)
    sensors=yaml.safe_load(open("config/sensors.yaml",encoding="utf-8"))["sensors"]
    components=[("test_rig","machine",None,[],[],"MachineTwin"),
        ("motor","motor","test_rig",["acc_motor","tach","current","temp_motor"],["overload"],"none (tracked only)"),
        ("gearbox","gearbox","test_rig",["acc_gb_housing","temp_gb_oil"],["tooth_crack_or_chip","wear"],"GearTwin"),
        ("gear_pair","gear pair","gearbox",["acc_gb_housing (shared housing sensor)"],["tooth_crack_or_chip","wear"],"GearTwin"),
        ("gb_input_bearing","bearing","gearbox",["acc_gb_input","temp_gb_input"],["outer_race","inner_race","roller"],"BearingTwin"),
        ("gb_output_bearing","bearing","gearbox",["acc_gb_output","temp_gb_output"],["outer_race","inner_race","roller"],"BearingTwin"),
        ("driven_bearing","bearing","test_rig",["acc_driven","temp_driven","load"],["impact","lubrication_loss","overload","outer_race","inner_race"],"BearingTwin")]
    lines=["# Component inventory","","SIMULATED inventory and assumed test rig layout.","","| Component | Type | Parent | Sensors | Expected failure modes | Twin |","|---|---|---|---|---|---|"]
    lines += [f"| {cid} | {typ} | {parent or '—'} | {', '.join(sids) or '—'} | {', '.join(modes) or '—'} | {twin} |" for cid,typ,parent,sids,modes,twin in components]
    Path("docs/COMPONENT_INVENTORY.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    fig,ax=plt.subplots(figsize=(12,4)); ax.axis("off")
    labels=["Sensors\nSIMULATED", "DAQ / gateway\nSIMULATED", "Validation", "Edge features\nSIMULATED", "Component twins\nSIMULATED", "Registry\nSQLite", "Machine twin\nSIMULATED", "Outputs\ncondition / flow / candidate"]
    xs=[.02,.15,.28,.40,.53,.66,.78,.90]
    for x,label in zip(xs,labels):
        box=FancyBboxPatch((x,.4),.085,.22,boxstyle="round,pad=.02",facecolor="#dceef8",edgecolor="#264b63")
        ax.add_patch(box); ax.text(x+.0425,.51,label,ha="center",va="center",fontsize=8)
    for x1,x2 in zip(xs[:-1],xs[1:]): ax.add_patch(FancyArrowPatch((x1+.085,.51),(x2,.51),arrowstyle="->",mutation_scale=10))
    ax.set_title("SIMULATED architecture with real IMS used only by existing bearing analysis",fontfamily="serif")
    fig.savefig("figures/system_architecture.png",dpi=300,bbox_inches="tight"); plt.close(fig)
    out=["# Day 12 summary tables","","All simulation rows are labelled SIMULATED. Sensor specifications are assumed, not manufacturer values.","","## Sensor catalogue", "| Component | Sensor | Quantity | Rate | Unit | Location |","|---|---|---|---:|---|---|"]
    out += [f"| {r['component_id']} | {r['sensor_id']} | {r['quantity']} | {r['fs']} Hz | {r['unit']} | {r['location']} |" for r in sensors]
    def append_csv(title,path,cols):
        out.extend(["",f"## {title}"])
        if Path(path).exists():
            frame=pd.read_csv(path)
            selected=[c for c in cols if c in frame.columns]
            out.append("| " + " | ".join(selected) + " |")
            out.append("|" + "|".join(["---"]*len(selected)) + "|")
            out.extend("| " + " | ".join(str(value) for value in row) + " |"
                       for row in frame[selected].itertuples(index=False, name=None))
        else: out.append("Run the task script to generate this table.")
    append_csv("Data volume and compute","results/compute/compute_study.csv",["stage","median_s","p95_s","label"])
    append_csv("Raw-fed versus feature-fed","results/compute/detection_comparison.csv",["path","detection_rate","delay_s","false_alarms_per_healthy_hour"])
    append_csv("Sensor ablation matrix","results/sensing/sensor_ablation.csv",["fault","sensor_subset","detection_rate","mean_delay_s","correct_cause_rate"])
    append_csv("Cascade batch","results/machine/cascade_batch.csv",["seed","candidate","injected_first","correct"])
    Path("results/summary_tables.md").write_text("\n".join(out)+"\n",encoding="utf-8")


if __name__ == "__main__": main()
