"""Day 4 cold-start study on a documented synthetic bearing signal."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from common import features, first_consecutive

ROOT = Path(__file__).resolve().parents[1]
FS, FILES, FAULT, INTERVAL_H = 20_000, 600, 350, 1 / 6
TRAIN_N = int(FILES * 0.14)
METHODS = ("iforest_5", "iforest_6", "rms")


def make_signal(rng: np.random.Generator, index: int, noise_scale: float = 1.0,
                fault_start: int = FAULT) -> np.ndarray:
    n = FS // 2
    t = np.arange(n) / FS
    load = 1.0 + rng.uniform(-0.1, 0.1)
    x = noise_scale * rng.normal(0, 0.20, n) + load * 0.35 * np.sin(2*np.pi*33.333*t)
    # Impacts recur at the specified BPFO; amplitude ramps after fault initiation.
    phase = (t * 236.0) % 1.0
    # Periodic bearing impacts excite a damped 4 kHz resonance. The envelope
    # of this ring-down repeats at the 236 Hz outer-race fault frequency.
    knock = np.exp(-phase * 60.0) * np.sin(2*np.pi*4000.0*t)
    growth = max(0, index - fault_start + 1) / max(1, FILES - fault_start)
    x += (0.015 + 0.95 * growth) * knock
    return x


def run(seed: int, noise_scale: float = 1.0, fault_hz: float = 236.0,
        contaminated: bool = False, retain_signals: bool = False):
    rng = np.random.default_rng(seed)
    fault_start = int(TRAIN_N * 0.95) if contaminated else FAULT
    fs, sigs = [], []
    for i in range(FILES):
        x = make_signal(rng, i, noise_scale, fault_start)
        fs.append(features(x, FS, fault_hz))
        if retain_signals:
            sigs.append(x.astype(np.float32))
    f = np.asarray(fs)
    train_n = TRAIN_N
    train = np.arange(train_n)
    predictions = {}
    for name, cols in (("iforest_5", slice(0, 5)), ("iforest_6", slice(0, 6))):
        model = IsolationForest(n_estimators=200, contamination="auto", random_state=seed, n_jobs=1)
        model.fit(f[train, cols])
        score = -model.decision_function(f[:, cols])
        threshold = float(score[train].mean() + 3 * score[train].std(ddof=0))
        predictions[name] = (score, threshold)
    rms = f[:, 0]
    rt = float(rms[train].mean() + 3 * rms[train].std(ddof=0))
    predictions["rms"] = (rms, rt)
    out = []
    fail = FILES - 1
    for name, (score, threshold) in predictions.items():
        alarm = first_consecutive(score, threshold)
        false = alarm is not None and alarm < fault_start
        lead = (fail - alarm) * INTERVAL_H if alarm is not None else np.nan
        out.append({"seed": seed, "scenario": "baseline", "method": name,
                    "alarm_file_index": alarm, "lead_time_hours": lead,
                    "detected": alarm is not None, "false_warning_before_fault": false})
    return f, predictions, out, (np.stack(sigs) if retain_signals else None)


def summarize(rows: list[dict], scenario: str) -> list[dict]:
    result=[]
    for method in METHODS:
        a=[r for r in rows if r["method"] == method]
        leads=np.asarray([r["lead_time_hours"] for r in a if r["detected"]], float)
        result.append({"scenario":scenario,"method":method,"lead_mean_h":float(leads.mean()) if len(leads) else None,
                       "lead_sd_h":float(leads.std(ddof=1)) if len(leads)>1 else (0.0 if len(leads)==1 else None),
                       "runs_detected":f"{sum(r['detected'] for r in a)}/{len(a)}",
                       "false_warnings_before_fault":f"{sum(r['false_warning_before_fault'] for r in a)}/{len(a)}"})
    return result


def main():
    all_rows=[]; summaries=[]; baseline_run=None
    scenarios=[("baseline",1.0,236.0,False), ("2x_noise",2.0,236.0,False),
               ("envelope_minus_3pct",1.0,236.0*0.97,False),
               ("envelope_plus_3pct",1.0,236.0*1.03,False),
               ("5pct_training_contamination",1.0,236.0,True)]
    for scenario, noise, hz, contam in scenarios:
        rows=[]
        for seed in range(10):
            f,pred,r,_=run(2024+seed,noise,hz,contam)
            for row in r: row["scenario"]=scenario
            rows.extend(r)
            if scenario=="baseline":
                all_rows.extend(r)
                if seed==0: baseline_run=(f,pred)
        summaries.extend(summarize(rows,scenario))
    pd.DataFrame(all_rows).to_csv(ROOT/"results/day4_run_details.csv",index=False)
    pd.DataFrame(summaries).to_csv(ROOT/"results/day4_results.csv",index=False)
    f,pred=baseline_run
    fig,ax=plt.subplots(1,2,figsize=(13,4.5))
    ax[0].plot(np.arange(FILES),f[:,0],lw=1); ax[0].axvline(FAULT,color="black",ls="--",label="fault start")
    ax[0].axvspan(0,TRAIN_N,color="green",alpha=.14,label="training region"); ax[0].set(xlabel="File index",ylabel="RMS",title="Run 1 RMS");ax[0].legend()
    score,threshold=pred["iforest_5"]
    ax[1].plot(np.arange(FILES),score,lw=1);ax[1].axhline(threshold,color="red",label="healthy mean + 3 SD")
    ax[1].axvline(FAULT,color="black",ls="--",label="fault start");ax[1].axvspan(0,TRAIN_N,color="green",alpha=.14,label="training region")
    ax[1].set(xlabel="File index",ylabel="Anomaly score",title="Run 1 IsolationForest (5 features)");ax[1].legend()
    fig.tight_layout();fig.savefig(ROOT/"figures/day4_rms_and_iforest.png",dpi=160);plt.close(fig)
    (ROOT/"results/day4_config.json").write_text(json.dumps({"fs_hz":FS,"file_seconds":.5,"files":FILES,"interval_minutes":10,"fault_start_file":FAULT,"train_files":TRAIN_N,"seeds":[2024+i for i in range(10)]},indent=2)+"\n")

if __name__ == "__main__": main()
