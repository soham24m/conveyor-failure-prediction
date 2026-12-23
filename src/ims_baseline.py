"""Day 5 IMS 2nd_test baseline. Requires the user-downloaded IMS archive."""
from __future__ import annotations
from pathlib import Path
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from common import features, first_consecutive
from data.loader import load_run

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data/ims/2nd_test"
FS=20_000
INTERVAL_H=10/60

def load_files():
    if not DATA.exists():
        raise FileNotFoundError(f"No IMS files found under {DATA}. Put the extracted 2nd_test directory there.")
    files,_,signals=load_run(DATA)
    rows=[]
    for signal in signals:
        # Bearing 1 is the first channel in the four- or eight-channel files.
        rows.append(features(signal[:,0],FS,236.0))
    return files,np.asarray(rows)

def main():
    files,x=load_files(); n=len(x); train_n=max(3,int(n*.14)); train=x[:train_n]
    outputs=[]; scores={}
    for method,cols in (("iforest_5",slice(0,5)),("iforest_6",slice(0,6))):
        model=IsolationForest(n_estimators=200,contamination="auto",random_state=2024,n_jobs=1).fit(train[:,cols])
        s=-model.decision_function(x[:,cols]); threshold=s[:train_n].mean()+3*s[:train_n].std(ddof=0)
        scores[method]=s; alarm=first_consecutive(s,threshold)
        outputs.append({"method":method,"first_alarm_file_index":alarm,
                        "first_alarm_timestamp":files[alarm].name if alarm is not None else None,
                        "hours_to_last_valid_snapshot":(n-1-alarm)*INTERVAL_H if alarm is not None else None,
                        "alarm_during_baseline":int(alarm is not None and alarm<train_n)})
    rms=x[:,0]; threshold=rms[:train_n].mean()+3*rms[:train_n].std(ddof=0); alarm=first_consecutive(rms,threshold)
    scores["rms"]=rms
    outputs.append({"method":"rms","first_alarm_file_index":alarm,
                    "first_alarm_timestamp":files[alarm].name if alarm is not None else None,
                    "hours_to_last_valid_snapshot":(n-1-alarm)*INTERVAL_H if alarm is not None else None,
                    "alarm_during_baseline":int(alarm is not None and alarm<train_n)})
    pd.DataFrame(outputs).to_csv(ROOT/"results/ims_results.csv",index=False)
    pd.DataFrame(x,columns=["rms","peak","kurtosis","crest_factor","skewness","envelope_energy"]).assign(file_index=np.arange(n),timestamp=[p.name for p in files]).to_csv(ROOT/"results/ims_features.csv",index=False)
    fig,ax=plt.subplots(4,1,figsize=(12,11),sharex=True)
    labels=[("rms","RMS"),("kurtosis","Kurtosis"),("envelope_energy","Envelope band energy"),("iforest_6","Anomaly score (6 features)")]
    for a,(col,label) in zip(ax,labels):
        y=scores[col] if col in scores else x[:,["rms","peak","kurtosis","crest_factor","skewness","envelope_energy"].index(col)]
        a.plot(y,lw=.8); a.set_ylabel(label)
        if col in scores:
            alarm=first_consecutive(y, (x[:train_n,0].mean()+3*x[:train_n,0].std()) if col=="rms" else float(np.mean(y[:train_n])+3*np.std(y[:train_n])))
            if alarm is not None:a.axvline(alarm,color="red",ls="--")
    ax[-1].set_xlabel("File index");fig.tight_layout();fig.savefig(ROOT/"figures/ims_baseline.png",dpi=160);plt.close(fig)
    valid_names={p.name for p in files}
    input_files=sorted(p for p in DATA.iterdir() if p.is_file() and not p.name.startswith("."))
    (ROOT/"results/ims_config.json").write_text(json.dumps({"valid_files":n,"input_files":len(input_files),"expected_snapshots":984,"rejected_files":[p.name for p in input_files if p.name not in valid_names],"train_files":train_n,"sampling_hz":FS,"channel":"bearing 1 (first column)","interval_minutes":10,"dataset_source":"Kaggle mirror of NASA/IMS bearing data","dataset_id":"vinayak123tyagi/bearing-dataset","dataset_url":"https://www.kaggle.com/datasets/vinayak123tyagi/bearing-dataset","incomplete":n<984,"lead_time_interpretation":"proxy to last valid observed snapshot; no confirmed fault time"},indent=2)+"\n")
    print("IMS baseline complete")
    print(pd.DataFrame(outputs).to_string(index=False))
    print("Saved: results/ims_results.csv, results/ims_features.csv, results/ims_config.json, figures/ims_baseline.png")
if __name__=="__main__":main()
