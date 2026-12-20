"""Save and visualize real output from the Day 4 simulator (seed 2024)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import PillowWriter
import numpy as np
import pandas as pd
from scipy.signal import butter, hilbert, sosfiltfilt
from sklearn.ensemble import IsolationForest

from sim_experiment import FILES, FS, FAULT, INTERVAL_H, TRAIN_N, run
from common import features as extract_features, first_consecutive

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"figures/proof"
DATA=ROOT/"data/sim"
SEED=2024

def env_spec(x):
    sos=butter(3,[2500,5000],btype="bandpass",fs=FS,output="sos")
    env=np.abs(hilbert(sosfiltfilt(sos,np.asarray(x,dtype=float))))
    spec=np.abs(np.fft.rfft(env-env.mean()))*2/len(env)
    return np.fft.rfftfreq(len(env),1/FS),spec

def amp_spectrum(x):
    y=np.asarray(x,dtype=float)-np.mean(x)
    return np.fft.rfftfreq(len(y),1/FS),2*np.abs(np.fft.rfft(y))/len(y)

def save_figure(fig,path):
    fig.tight_layout();fig.savefig(path,dpi=150);plt.close(fig)

def main():
    PROOF.mkdir(parents=True,exist_ok=True);DATA.mkdir(parents=True,exist_ok=True)
    features,predictions,rows,signals=run(SEED,retain_signals=True)
    if signals is None or signals.shape!=(FILES,FS//2):
        raise RuntimeError("Simulator did not return the required run 1 signal array.")
    alarm_start=None
    npz_path=DATA/"run1_signals.npz"
    np.savez_compressed(npz_path,signals=signals.astype(np.float32),
        file_times_minutes=(np.arange(FILES,dtype=np.float32)*10),fault_start_index=np.array(FAULT,dtype=np.int32),seed=np.array(SEED,dtype=np.int32))
    npz_bytes=npz_path.stat().st_size
    with np.load(npz_path) as archive:
        saved_signals=archive["signals"].copy()
        shape=saved_signals.shape
        no_after=bool(np.all(np.arange(TRAIN_N)<FAULT))
    # Re-extract from the committed float32 NPZ, then fit the proof model on
    # those persisted rows. The plot and CSV therefore trace to saved bytes.
    persisted_features=np.stack([extract_features(x,FS,236.0) for x in saved_signals])
    model=IsolationForest(n_estimators=200,contamination="auto",random_state=SEED,n_jobs=1)
    model.fit(persisted_features[:TRAIN_N,:6])
    score=-model.decision_function(persisted_features[:,:6])
    threshold=float(score[:TRAIN_N].mean()+3*score[:TRAIN_N].std(ddof=0))
    alarm_start=first_consecutive(score,threshold)
    alarm_flag=np.zeros(FILES,dtype=bool)
    if alarm_start is not None:alarm_flag[alarm_start]=True
    detail=pd.DataFrame({"file_index":np.arange(FILES),"time_minutes":np.arange(FILES)*10,
        "rms":persisted_features[:,0],"peak":persisted_features[:,1],"kurtosis":persisted_features[:,2],
        "crest_factor":persisted_features[:,3],"skewness":persisted_features[:,4],"envelope_feature":persisted_features[:,5],
        "anomaly_score":score,"anomaly_threshold":threshold,"alarm_flag":alarm_flag,
        "label":np.where(np.arange(FILES)<FAULT,"healthy","faulty")})
    detail.to_csv(DATA/"run1_features.csv",index=False)
    if npz_bytes>=100*1024*1024:raise RuntimeError(f"Signal archive exceeds 100 MB: {npz_bytes} bytes")
    check=(f"# Day 4 saved-data check\n\n"
      f"| Check | Value |\n|---|---:|\n"
      f"| Signal array shape | {shape} (files, samples) |\n"
      f"| Compressed NPZ size | {npz_bytes:,} bytes ({npz_bytes/1024/1024:.2f} MiB) |\n"
      f"| Sampling rate | {FS:,} Hz |\n| Seconds per file | 0.5 s |\n| Number of files | {FILES} |\n"
      f"| Fault start file index | {FAULT} |\n| Training file indices | 0 through {TRAIN_N-1} (zero-based, inclusive) |\n"
      f"| Training rows | {TRAIN_N} |\n| No training row at or after fault start | {no_after} |\n"
      f"| Run 1 seed | {SEED} |\n| First six-feature alarm file | {alarm_start if alarm_start is not None else 'none'} |\n\n"
      "Training membership is the first 84 rows only. File 350 and every later file are excluded. The NPZ stores float32 signal samples and minute offsets. The CSV alarm_flag is true only on the first file of the three-consecutive-score alarm sequence.\n")
    (ROOT/"results/day4_data_check.md").write_text(check)

    # 01: literal waveforms read back from the saved NPZ.
    data=saved_signals
    t=np.arange(data.shape[1])/FS
    fig,ax=plt.subplots(figsize=(10,4.5))
    ax.plot(t,data[50],lw=.8,label="Healthy file 50")
    ax.plot(t,data[580],lw=.8,label="Late-fault file 580",alpha=.8)
    ax.set(xlabel="Time (s)",ylabel="Acceleration (simulated units)",title="Saved run 1 waveforms: healthy and late fault");ax.legend()
    save_figure(fig,PROOF/"01_raw_waveform.png")

    # 02: FFTs from the same two stored files.
    fig,ax=plt.subplots(figsize=(10,4.5))
    for i,label in [(50,"Healthy file 50"),(580,"Late-fault file 580")]:
        fq,a=amp_spectrum(data[i]);m=fq<=1000;ax.plot(fq[m],a[m],lw=.9,label=label)
    for hz,label in [(33.3,"Shaft 33.3 Hz"),(236,"Fault 236 Hz")]:ax.axvline(hz,ls="--",lw=1,label=label)
    ax.set(xlabel="Frequency (Hz)",ylabel="FFT amplitude (simulated units)",title="FFT amplitude spectrum");ax.legend(ncol=2)
    save_figure(fig,PROOF/"02_spectrum.png")

    # 03: same simulator samples, filtered Hilbert envelope spectrum.
    fig,ax=plt.subplots(figsize=(10,4.5))
    for i,label in [(50,"Healthy file 50"),(580,"Late-fault file 580")]:
        fq,a=env_spec(data[i]);m=fq<=500;ax.plot(fq[m],a[m],lw=.9,label=label)
    ax.axvline(236,color="red",ls="--",label="BPFO target 236 Hz")
    ax.set(xlabel="Envelope frequency (Hz)",ylabel="Envelope spectrum amplitude (simulated units)",title="Hilbert envelope spectrum after 2.5–5 kHz resonance band-pass");ax.legend()
    save_figure(fig,PROOF/"03_envelope_spectrum.png")

    # 04: envelope-spectrum amplitude per stored file shows the BPFO growth.
    freq=np.fft.rfftfreq(data.shape[1],1/FS);keep=freq<=500
    spectra=np.empty((FILES,int(keep.sum())),dtype=np.float32)
    for i,x in enumerate(data):spectra[i]=env_spec(x)[1][keep]
    level=20*np.log10(spectra.T+1e-8)
    fig,ax=plt.subplots(figsize=(10,5))
    im=ax.imshow(level,origin="lower",aspect="auto",extent=[0,FILES-1,freq[keep][0],freq[keep][-1]],cmap="magma",vmin=np.percentile(level,15),vmax=np.percentile(level,99.8))
    ax.axvline(FAULT,color="cyan",ls="--",label="Fault start: file 350");ax.set(xlabel="File number (zero-based)",ylabel="Envelope frequency (Hz)",title="Run 1 envelope-spectrum amplitude by file (dB re 1 unit)");ax.legend()
    fig.colorbar(im,ax=ax,label="Envelope amplitude (dB re 1 simulated unit)");save_figure(fig,PROOF/"04_waterfall.png")

    # 05: model input feature trends, read from CSV that came from run().
    fig,axs=plt.subplots(4,1,figsize=(10,9),sharex=True)
    for ax,col,label in zip(axs,["rms","kurtosis","crest_factor","envelope_feature"],["RMS (simulated units)","Kurtosis (dimensionless)","Crest factor (dimensionless)","Envelope band energy (squared spectrum units)"]):
        ax.plot(detail.file_index,detail[col],lw=.8);ax.axvspan(0,TRAIN_N-1,color="green",alpha=.13);ax.axvline(FAULT,color="black",ls="--");ax.set_ylabel(label)
    axs[0].set_title("Run 1 features from the saved simulated signals");axs[-1].set_xlabel("File number (zero-based)")
    save_figure(fig,PROOF/"05_feature_trends.png")

    # 06: score generated by the actual fitted six-feature IsolationForest.
    fig,ax=plt.subplots(figsize=(10,4.8));ax.plot(np.arange(FILES),score,lw=.9,label="IsolationForest anomaly score")
    ax.axvspan(0,TRAIN_N-1,color="green",alpha=.16,label=f"Training: {TRAIN_N} files")
    ax.axhline(threshold,color="red",ls="--",label="Healthy mean + 3 SD threshold")
    ax.axvline(FAULT,color="black",ls="--",label="Fault start: file 350");ax.axvline(FILES-1,color="purple",ls=":",label="Failure end: file 599")
    if alarm_start is not None:ax.scatter([alarm_start],[score[alarm_start]],color="orange",zorder=4,label=f"First alarm: file {alarm_start}")
    ax.text(.02,.97,f"Training files: {TRAIN_N}\nFirst alarm file: {alarm_start if alarm_start is not None else 'none'}",transform=ax.transAxes,va="top",bbox={"facecolor":"white","alpha":.9})
    ax.set(xlabel="File number (zero-based)",ylabel="Anomaly score (−decision_function)",title="IsolationForest fit and scored on run 1 saved features");ax.legend(ncol=2,fontsize=8)
    save_figure(fig,PROOF/"06_model_used_this_data.png")

    # 07: all actual baseline seed outcomes; missing detections remain blank.
    runs=pd.read_csv(ROOT/"results/day4_run_details.csv")
    runs=runs[runs.scenario=="baseline"].copy();runs["run"]=runs.seed-2023
    methods=["iforest_5","iforest_6","rms"]
    fig,ax=plt.subplots(figsize=(10,4.8));x=np.arange(1,11);width=.24
    for j,meth in enumerate(methods):
        vals=runs[runs.method==meth].set_index("run").reindex(x).lead_time_hours
        ax.bar(x+(j-1)*width,vals,width,label=meth)
    ax.set_xticks(x);ax.set(xlabel="Run number",ylabel="Lead time before final file (hours)",title="Day 4 lead time by run and method (missing bars = no alarm)");ax.legend()
    save_figure(fig,PROOF/"07_ten_runs.png")

    # 100-frame animation from stored waveform and envelope spectra.
    from matplotlib.animation import FuncAnimation
    fig,(a1,a2)=plt.subplots(2,1,figsize=(8,6));line1,=a1.plot([],[],lw=.75);line2,=a2.plot([],[],lw=.9)
    a1.set(xlim=(0,.5),ylim=(float(data.min())*1.05,float(data.max())*1.05),xlabel="Time (s)",ylabel="Acceleration (simulated units)")
    a2.set(xlim=(0,500),ylim=(0,float(max(env_spec(data[580])[1][env_spec(data[580])[0]<=500]))*1.1),xlabel="Envelope frequency (Hz)",ylabel="Amplitude")
    a2.axvline(236,color="red",ls="--");title=fig.suptitle("")
    frame_indices=np.linspace(0,FILES-1,100,dtype=int)
    def update(frame):
        i=int(frame_indices[frame]);fq,es=env_spec(data[i]);mask=fq<=500
        line1.set_data(t,data[i]);line2.set_data(fq[mask],es[mask]);title.set_text(f"Run 1 simulated signal — file {i} of {FILES-1}")
        return line1,line2,title
    anim=FuncAnimation(fig,update,frames=len(frame_indices),blit=False)
    anim.save(PROOF/"signal_growth.gif",writer=PillowWriter(fps=8),dpi=85);plt.close(fig)

if __name__=="__main__":main()
