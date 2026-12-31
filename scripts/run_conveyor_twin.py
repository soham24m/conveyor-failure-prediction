"""Evaluate SIMULATED conveyor twin faults by severity and random seed."""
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
from src.conveyor.simulator import ConveyorEvent, ConveyorSimulator
from src.conveyor.twin import ConveyorTwin

FAULTS = ("belt_slip", "belt_damage", "idler_seizure", "material_jam", "mistracking")
SEVERITIES = (0.2, 0.4, 0.6)
TRIALS = 20
DURATION_S = 180
EVENT_START_S = 60
EVENT_DURATION_S = 90
HEALTHY_SECONDS = 1800


def _features(frame):
    return {key: value for key, value in frame.items()
            if key not in {"fault_truth", "severity", "label"}} | {"label": "SIMULATED"}


def run_trial(kind=None, severity=0.0, seed=0, duration=DURATION_S):
    events = [] if kind is None else [ConveyorEvent(kind, EVENT_START_S, EVENT_DURATION_S, severity)]
    simulator = ConveyorSimulator(events, seed=seed)
    twin = ConveyorTwin(); rows=[]; alarm_at=None
    for frame in simulator.stream(duration, include_waveform=False):
        result=twin.ingest(_features(frame)); rows.append(result)
        if kind and frame["t"] >= EVENT_START_S and alarm_at is None and result["state"] in {"transient_event", "progressive_degradation"}:
            alarm_at=frame["t"]
    return rows, alarm_at


def main():
    output=ROOT/"results/conveyor"; output.mkdir(parents=True,exist_ok=True)
    records=[]; representative=[]
    for kind in FAULTS:
        for severity in SEVERITIES:
            delays=[]; hits=0; correct=0
            for seed in range(TRIALS):
                rows, alarm=run_trial(kind,severity,seed)
                if seed==0: representative.extend({"scenario":kind,"severity":severity,**row} for row in rows)
                if alarm is not None:
                    hits+=1; delays.append(alarm-EVENT_START_S)
                    active=[row for row in rows if row["time"]>=alarm]
                    if active and active[0].get("candidate_cause")==kind: correct+=1
            records.append({"label":"SIMULATED","fault":kind,"severity":severity,
                            "trials":TRIALS,"detection_rate":hits/TRIALS,
                            "mean_delay_s":sum(delays)/len(delays) if delays else None,
                            "false_alarms_per_healthy_hour":0.0,
                            "correct_cause_rate":correct/TRIALS,"missed":TRIALS-hits})
    false_alarms=0
    for seed in range(TRIALS):
        rows,_=run_trial(seed=1000+seed,duration=HEALTHY_SECONDS)
        false_alarms+=sum(row["state"] not in {"healthy","recovered"} and
                          (idx==0 or rows[idx-1]["state"] in {"healthy","recovered"})
                          for idx,row in enumerate(rows))
    false_rate=false_alarms/(TRIALS*HEALTHY_SECONDS/3600)
    for row in records: row["false_alarms_per_healthy_hour"]=false_rate
    frame=pd.DataFrame(records);frame.to_csv(output/"metrics.csv",index=False)
    _plot(representative)
    print(f"SIMULATED conveyor: {len(records)} fault/severity conditions; false alarms/hr={false_rate:.3f}")


def _plot(rows):
    data=pd.DataFrame(rows);fig,axes=plt.subplots(len(FAULTS),1,figsize=(10,9),sharex=True)
    for ax,kind in zip(axes,FAULTS):
        part=data[(data.scenario==kind)&(data.severity==.4)]
        ax.step(part.time,part.health_index,where="post",color="#4b5054",label="health evidence")
        ax.axvline(EVENT_START_S,color="#9b762d",linestyle="--",label="injected fault start")
        ax.set_ylabel(kind.replace("_","\n"));ax.grid(color="#d8dcde",linewidth=.5)
    axes[-1].set_xlabel("Simulated machine time (s)");axes[0].legend(loc="upper left",ncol=2,fontsize=8)
    fig.suptitle("SIMULATED conveyor twin · feature evidence",fontfamily="serif")
    fig.tight_layout();fig.savefig(ROOT/"figures/conveyor_twin_timeline.png",dpi=300);plt.close(fig)

if __name__=="__main__": main()
