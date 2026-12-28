import numpy as np
import pytest
import yaml

from src.sensing.acquisition import SimulatedDAQ, load_catalogue
from src.sensing.schema import SensorMessage, validate
from src.sensing.edge import compute_features, compute_gear_features
from src.registry.registry import Registry
from src.twin.twin import BearingTwin
from src.twin.stream import MachineSimulator
from src.gearbox.features import gear_features, estimate_speed
from src.gearbox.simulator import GearSimulator, GearEvent
from src.gearbox.twin import GearTwin
from src.components.machine import MachineTwin


def test_catalogue_and_validation_issues(tmp_path):
    cat = load_catalogue(); assert len(cat) >= 13
    msg = SensorMessage(1,"temp_motor","motor",0,1,"wrong",np.array([np.nan]),[])
    issues=validate(msg,cat)
    assert {"unit_mismatch","non_finite"} <= set(issues)
    clip=SensorMessage(1,"temp_motor","motor",0,1,"degC",np.array([150.0]),[])
    assert "clipping" in validate(clip,cat)
    stale=SensorMessage(1,"temp_motor","motor",0,1,"degC",np.ones(8),[])
    assert "stale_data" in validate(stale,cat)
    gap=SensorMessage(1,"temp_motor","motor",3,1,"degC",np.array([30.]),[])
    assert "gap" in validate(gap,cat,previous_t=0)
    assert yaml.safe_load(open("config/machine.yaml",encoding="utf-8"))["dependencies"]


def test_acquisition_rates_and_alignment():
    daq=SimulatedDAQ(3,dropout_sensors={"temp_motor":{1}},seed=4)
    messages=list(daq.stream()); assert sum(m.sensor_id=="temp_motor" for m in messages)==2
    assert all(len(m.samples)==int(m.fs) for m in messages)
    assert len(daq.align(messages))==3
    assert next(m for m in messages if m.sensor_id=="acc_motor").fs==20000
    faulted=list(SimulatedDAQ(6,fault_times={"lubrication_loss":set(range(2,6)),
                                "overload":{4},"gear_fault":set(range(2,6))},seed=5).stream())
    oil=[float(m.samples.mean()) for m in faulted if m.sensor_id=="temp_gb_oil"]
    assert oil[-1]>oil[0]
    overload_load=[m.samples.mean() for m in faulted if m.sensor_id=="load"]
    assert overload_load[4]>overload_load[0]


def test_registry_routes_and_persists_state(tmp_path):
    reg=Registry(tmp_path/"r.sqlite"); twin=BearingTwin(); reg.register("driven_bearing","bearing",sensor_ids=["acc_driven"],twin=twin)
    msg=next(MachineSimulator(1,seed=3).stream())
    wrapper=type("M",(),{"sensor_id":"acc_driven","t_start":msg["t"],"samples":msg["samples"]})()
    assert reg.route(wrapper)["component"]=="bearing"
    reg.record_event(1,2,"impact","driven_bearing",1,"injected",["acc_driven"],["rms"])
    reg.record_health(1,"acc_driven",1,[]); reg.export_csv(tmp_path)
    assert (tmp_path/"events.csv").exists() and (tmp_path/"sensor_health.csv").exists()


def test_registry_records_detected_state_and_traceability(tmp_path):
    class AlertTwin:
        def current_condition(self): return {"component":"motor"}
        def ingest(self, message): return {"state":"transient_event","health_index":3.0,"reason":"simulated alert"}
    reg=Registry(tmp_path/"alert.sqlite"); reg.register("motor","motor",sensor_ids=["acc_motor"],twin=AlertTwin())
    wrapper=type("M",(),{"sensor_id":"acc_motor","t_start":10.0,"samples":np.ones(8)})()
    assert reg.route(wrapper)["state"]=="transient_event"
    assert len(reg.history("motor"))==1
    with reg.db() as db:
        event=db.execute("SELECT source,sensors,features,label FROM events").fetchone()
    assert event[0]=="detected" and event[1]=="acc_motor" and event[3]=="SIMULATED"


def test_feature_fed_twin_matches_raw_fed_twin():
    raw=next(MachineSimulator(1,seed=32).stream())
    message=type("M",(),{"sensor_id":"acc_driven","component_id":"driven_bearing","t_start":0.,"fs":20000.,"unit":"m/s^2","samples":raw["samples"],"quality_flags":[]})()
    fm,_=compute_features(message)
    a=BearingTwin().ingest(raw); b=BearingTwin().ingest_features(fm)
    assert a["state"]==b["state"]
    assert a["health_index"]==pytest.approx(b["health_index"],abs=1e-7)


def test_feature_fed_gear_twin_matches_raw_fed_twin():
    raw_twin=GearTwin(); feature_twin=GearTwin()
    for message in GearSimulator(12,seed=44).stream():
        wrapper=type("M",(),{"sensor_id":"acc_gb_housing","component_id":"gearbox",
            "t_start":message["t"],"samples":message["samples"],"load":1.0})()
        edge,_=compute_gear_features(wrapper,message["rpm"])
        raw=raw_twin.ingest(message); feature=feature_twin.ingest_features(edge)
    assert raw["state"]==feature["state"]
    assert raw["health_index"]==pytest.approx(feature["health_index"],abs=1e-7)


def test_gear_indicators_and_speed_estimator():
    healthy=next(GearSimulator(1,seed=2).stream())
    chip=list(GearSimulator(7,events=[GearEvent("tooth_crack_or_chip",5,2,1.0)],seed=2).stream())[-1]
    h=gear_features(healthy["samples"],healthy["rpm"]); c=gear_features(chip["samples"],chip["rpm"])
    assert c["sideband_level_factor"]>h["sideband_level_factor"]
    t=np.arange(20000)/20000; clean=np.sin(2*np.pi*(2000/60)*t)
    assert estimate_speed(clean)==pytest.approx(2000,abs=15)
    states=[GearTwin().current_condition()["state"]]
    assert states==["healthy"]


def test_machine_healthy_capacity_and_delayed_dependency():
    class GearComponent:
        def current_condition(self): return {"component":"gearbox","state":"healthy","health_index":0,"time":0}
    machine=MachineTwin([GearComponent()])
    assert machine.machine_condition()["throughput"]==1.0
    machine.latest["gearbox"]={"state":"progressive_degradation","health_index":40,"time":20}
    machine.onsets["gearbox"]=20
    assert machine.machine_condition()["throughput"]<1.0
    effects=machine.propagated_effects(23)
    assert {row["effect"] for row in effects}=={"current_ripple","vibration_leakage"}
    machine.latest["gearbox"]["state"]="failed"
    assert machine.machine_condition()["throughput"]==0.0
