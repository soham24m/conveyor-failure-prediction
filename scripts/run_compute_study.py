"""Measure SIMULATED serialization volume, feature costs, and raw/edge agreement."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json, platform, statistics, time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from src.sensing.acquisition import load_catalogue
from src.sensing.schema import SensorMessage
from src.sensing.edge import compute_features
from src.twin.stream import MachineSimulator
from src.twin.events import Event
from src.twin.twin import BearingTwin
from src.gearbox.twin import GearTwin
from src.gearbox.simulator import GearSimulator

FLOAT_BYTES = 4  # Assumed wire representation: float32.
FEATURES_PER_SECOND = 6  # Existing BearingTwin features retained at one-second cadence.
PLOT_DPI = 300


def main():
    Path("results/compute").mkdir(parents=True, exist_ok=True); Path("figures").mkdir(exist_ok=True)
    cat = load_catalogue(); rows=[]
    for sid,spec in cat.items():
        raw = spec["fs"]*FLOAT_BYTES*3600
        feat_rate = FEATURES_PER_SECOND if spec["type"] == "accelerometer" else 1
        feat = feat_rate*FLOAT_BYTES*3600
        rows.append({"sensor_id":sid,"raw_bytes_hour":int(raw),"features_bytes_hour":int(feat),
                     "reduction_ratio":float(raw/max(feat,1)),"label":"CALCULATED from assumed YAML rate and float32"})
    print("CALCULATED sensor volumes", flush=True)
    total_raw=sum(r["raw_bytes_hour"] for r in rows); total_feat=sum(r["features_bytes_hour"] for r in rows)
    rng=np.random.default_rng(8); sample=rng.normal(size=20480).astype(np.float32)
    msg=SensorMessage(1,"acc_driven","driven_bearing",0,20000,"m/s^2",sample,[])
    times=[]
    for _ in range(30):
        _,elapsed=compute_features(msg); times.append(elapsed)
    print("MEASURED edge feature times", flush=True)
    # Measure twin step from a precomputed feature vector, which isolates twin state update.
    edge,_=compute_features(msg); twin_times=[]
    for _ in range(100):
        tw=BearingTwin(); start=time.perf_counter()
        for i in range(10):
            edge.t_start=float(i); tw.ingest_features(edge)
        twin_times.append((time.perf_counter()-start)/10)
    # Measure full rig component path with both existing twins on every message.
    full_b = [BearingTwin() for _ in range(3)]; full_g = GearTwin(); gear_times=[]; rig_started=time.perf_counter()
    bearing_streams=[MachineSimulator(1800,seed=122+i).stream() for i in range(3)]
    motor_stream=MachineSimulator(1800,seed=129).stream(); gear_stream=GearSimulator(1800,seed=124).stream()
    for bearing_messages, motor_message, gm in zip(zip(*bearing_streams), motor_stream, gear_stream):
        for twin, bm in zip(full_b,bearing_messages): twin.ingest(bm)
        compute_features(SensorMessage(1,"acc_motor","motor",motor_message["t"],20000,"m/s^2",motor_message["samples"],[]))
        gstart=time.perf_counter(); full_g.ingest(gm); gear_times.append(time.perf_counter()-gstart)
    rig_elapsed=time.perf_counter()-rig_started
    # Thirty-minute healthy raw-fed stretch is the requested false-alarm measurement.
    healthy=BearingTwin(); healthy_edge=BearingTwin(); false=0; false_edge=0
    for m in MachineSimulator(1800,seed=121).stream():
        if healthy.ingest(m)["state"] in {"transient_event","progressive_degradation"}: false+=1
        fm,_=compute_features(SensorMessage(1,"acc_driven","driven_bearing",m["t"],20000,"m/s^2",m["samples"],[]))
        if healthy_edge.ingest_features(fm)["state"] in {"transient_event","progressive_degradation"}: false_edge+=1
        if int(m["t"]) and int(m["t"]) % 300 == 0: print("healthy seconds", int(m["t"]), flush=True)
    # A seeded transient comparison; raw-fed and edge-fed twins receive same windows.
    raw= BearingTwin(); fed=BearingTwin(); raw_states=[]; fed_states=[]
    for m in MachineSimulator(90,events=[Event("impact",30,12,2.0)],seed=123).stream():
        raw_states.append(raw.ingest(m)["state"])
        fm,_=compute_features(SensorMessage(1,"acc_driven","driven_bearing",m["t"],20000,"m/s^2",m["samples"],[]))
        fed_states.append(fed.ingest_features(fm)["state"])
    agree=float(np.mean(np.asarray(raw_states)==np.asarray(fed_states)))
    detection_rows=[]
    for name,states,false_count in (("raw-fed",raw_states,false),("feature-fed",fed_states,false_edge)):
        post=states[30:]
        delay=next((i for i,state in enumerate(post) if state=="transient_event"),None)
        detection_rows.append({"path":name,"detection_rate":float(delay is not None),"delay_s":delay,
                               "false_alarms_per_healthy_hour":false_count/0.5,"label":"SIMULATED"})
    pd.DataFrame(detection_rows).to_csv("results/compute/detection_comparison.csv",index=False)
    platform_text=f"{platform.platform()} / {platform.processor() or platform.machine()}"
    record=[{"stage":"bearing_feature_extraction_median_s","median_s":statistics.median(times),"p95_s":float(np.percentile(times,95)),"label":"MEASURED"},
            {"stage":"twin_step_median_s","median_s":statistics.median(twin_times),"p95_s":float(np.percentile(twin_times,95)),"label":"MEASURED"},
            {"stage":"gearbox_twin_step_median_s","median_s":statistics.median(gear_times),"p95_s":float(np.percentile(gear_times,95)),"label":"MEASURED"},
            {"stage":"whole_rig_3_bearings_gearbox_motor_feature_path","median_s":rig_elapsed/1800,"p95_s":None,"label":"MEASURED per SIMULATED second"},
            {"stage":"estimated_rigs_realtime","median_s":1/max(rig_elapsed/1800,1e-12),"p95_s":None,"label":"ESTIMATE"}]
    pd.DataFrame(record).to_csv("results/compute/compute_study.csv",index=False)
    summary={"label":"MEASURED/CALCULATED/ESTIMATE as marked","platform":platform_text,"raw_total_bytes_hour":total_raw,
             "features_total_bytes_hour":total_feat,"bandwidth_reduction_ratio":total_raw/total_feat,
             "healthy_30_min_false_alarms_raw":false,"healthy_30_min_false_alarms_features":false_edge,
             "healthy_duration_s":1800,"raw_feature_state_agreement":agree,
             "fault_detection_rate_raw":float(any(s=="transient_event" for s in raw_states[30:])),
             "fault_detection_rate_features":float(any(s=="transient_event" for s in fed_states[30:])),
             "raw_detection_delay_s":(next((i for i,s in enumerate(raw_states[30:]) if s=="transient_event"),None)),
             "feature_detection_delay_s":(next((i for i,s in enumerate(fed_states[30:]) if s=="transient_event"),None)),
             "healthy_false_alarm_rate_per_hour_raw":false/0.5,
             "healthy_false_alarm_rate_per_hour_features":false_edge/0.5,
             "volume_rows":rows,"compute_rows":record}
    Path("results/compute/summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    fig,axes=plt.subplots(1,2,figsize=(11,4)); axes[0].bar(["raw","features"],[total_raw/1e6,total_feat/1e6]); axes[0].set_ylabel("MB/hour (calculated)")
    axes[1].bar(["features","twin"],[statistics.median(times),statistics.median(twin_times)]); axes[1].set_ylabel("seconds per window (measured)")
    fig.suptitle("SIMULATED data volume and measured compute"); fig.tight_layout(); fig.savefig("figures/compute_volume_vs_time.png",dpi=PLOT_DPI); plt.close(fig)
    print("Platform",platform_text); print(pd.DataFrame(rows).to_string(index=False)); print(pd.DataFrame(record).to_string(index=False)); print(json.dumps({k:v for k,v in summary.items() if k not in {"volume_rows","compute_rows"}},indent=2))


if __name__ == "__main__": main()
