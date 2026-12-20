"""Day 5 IMS 2nd_test baseline. Requires the user-downloaded IMS archive."""
from __future__ import annotations
from pathlib import Path
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from common import features, first_consecutive

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/ims/2nd_test"
FS=20_000
INTERVAL_H=10/60

def load_files():
    files=sorted(p for p in DATA.iterdir() if p.is_file() and not p.name.startswith(".")) if DATA.exists() else []
    if not files:
        raise FileNotFoundError(f"No IMS files found under {DATA}. Extract NASA IMS.zip and put its 2nd_test directory there.")
    rows=[]
    for p in files:
        raw=pd.read_csv(p,sep=r"\s+",header=None).apply(pd.to_numeric,errors="coerce").dropna(axis=1,how="all").dropna()
        if raw.shape[1]<1: raise ValueError(f"Could not parse numeric channel data in {p}")
        # IMS files have eight columns: bearing 1 is the first channel.
        rows.append(features(raw.iloc[:,0].to_numpy(),FS,236.0))
    return files,np.asarray(rows)

def main():
    files,x=load_files(); n=len(x); train_n=max(3,int(n*.14)); train=x[:train_n]
    outputs=[]; scores={}
    for method,cols in (("iforest_5",slice(0,5)),("iforest_6",slice(0,6))):
        model=IsolationForest(n_estimators=200,contamination="auto",random_state=2024,n_jobs=1).fit(train[:,cols])
        s=-model.decision_function(x[:,cols]); threshold=s[:train_n].mean()+3*s[:train_n].std(ddof=0)
        scores[method]=s; alarm=first_consecutive(s,threshold)
        outputs.append({"method":method,"first_alarm_file_index":alarm,"lead_time_hours":(n-1-alarm)*INTERVAL_H if alarm is not None else None,
                        "early_false_alarms":int(alarm is not None and alarm<train_n)})
    rms=x[:,0]; threshold=rms[:train_n].mean()+3*rms[:train_n].std(ddof=0); alarm=first_consecutive(rms,threshold)
    scores["rms"]=rms
    outputs.append({"method":"rms","first_alarm_file_index":alarm,"lead_time_hours":(n-1-alarm)*INTERVAL_H if alarm is not None else None,
                    "early_false_alarms":int(alarm is not None and alarm<train_n)})
    pd.DataFrame(outputs).to_csv(ROOT/"results/ims_results.csv",index=False)
    pd.DataFrame(x,columns=["rms","peak","kurtosis","crest_factor","skewness","envelope_energy"]).assign(file_index=np.arange(n)).to_csv(ROOT/"results/ims_features.csv",index=False)
    fig,ax=plt.subplots(4,1,figsize=(12,11),sharex=True)
    labels=[("rms","RMS"),("kurtosis","Kurtosis"),("envelope_energy","Envelope band energy"),("iforest_6","Anomaly score (6 features)")]
    for a,(col,label) in zip(ax,labels):
        y=scores[col] if col in scores else x[:,["rms","peak","kurtosis","crest_factor","skewness","envelope_energy"].index(col)]
        a.plot(y,lw=.8); a.set_ylabel(label)
        if col in scores:
            alarm=first_consecutive(y, (x[:train_n,0].mean()+3*x[:train_n,0].std()) if col=="rms" else float(np.mean(y[:train_n])+3*np.std(y[:train_n])))
            if alarm is not None:a.axvline(alarm,color="red",ls="--")
    ax[-1].set_xlabel("File index");fig.tight_layout();fig.savefig(ROOT/"figures/ims_baseline.png",dpi=160);plt.close(fig)
    (ROOT/"results/ims_config.json").write_text(json.dumps({"files":n,"train_files":train_n,"sampling_hz":FS,"channel":"bearing 1 (first column)","interval_minutes":10},indent=2)+"\n")
if __name__=="__main__":main()
