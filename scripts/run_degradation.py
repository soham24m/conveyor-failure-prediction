"""Run prospective linear and physics-motivated IMS HI degradation fits."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rul.degradation import (EXTRAPOLATION_HORIZON_MULTIPLIER, fit_exponential,
                             fit_linear, prospective_rows)  # noqa: E402
from rul.health_index import load_health_index  # noqa: E402

INTERVAL_HOURS = 1 / 6  # One IMS snapshot is recorded every ten minutes.
BASELINE_SNAPSHOTS = 135  # First 135 snapshots are the established healthy baseline.
ALARM_MARKERS = {"iforest_6": 627, "rms": 532, "iforest_5": 647}  # Existing baseline alarms.
CUTOFFS = (0.25, 0.50, 0.75)  # Prospective training fractions after onset.
FAILURE_TAIL_COUNT = 10  # End-of-record proxy uses the final ten valid snapshots.
PLOT_DPI = 300  # Deliver the report figure at publication-ready raster resolution.


def main() -> None:
    hi = load_health_index(ROOT / "results/ims_features.csv", INTERVAL_HOURS)
    values = hi.to_numpy()
    rows = prospective_rows(values, INTERVAL_HOURS, ALARM_MARKERS, CUTOFFS)
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(out / "ims_degradation.csv", index=False)
    failure_level = float(np.median(values[-FAILURE_TAIL_COUNT:]))
    config = {
        "valid_snapshots": len(values), "baseline_snapshots": BASELINE_SNAPSHOTS,
        "ewma_alpha": 0.15, "interval_hours": INTERVAL_HOURS,
        "hi_detector": "six-feature IsolationForest; fitted on first 135 snapshots",
        "hi_transform": "baseline-standardized score -> softplus -> log10 -> EWMA(alpha=0.15)",
        "failure_level_proxy": failure_level,
        "failure_level_note": "Median of final 10 valid HI values; end-of-record proxy, not confirmed failure level.",
        "onsets": ALARM_MARKERS, "cutoffs": CUTOFFS,
        "extrapolation_horizon_multiplier": EXTRAPOLATION_HORIZON_MULTIPLIER,
        "notes": ["Single IMS run and single bearing.", "Dataset is incomplete and has one excluded truncated snapshot.",
                  "T_act and T_hat are relative hours since selected alarm onset.",
                  "No verified failure timestamp; errors compare forecasts with an end-of-record proxy crossing.",
                  "Cutoffs at or after T_act are retrospective fit diagnostics, not prospective forecasts.",
                  "Exponential growth is a physics-motivated assumption, not a PINN."],
    }
    (out / "ims_degradation.json").write_text(json.dumps(config, indent=2) + "\n")
    make_figure(hi, failure_level, ROOT / "figures/ims_degradation_fit.png")
    print(pd.DataFrame(rows).to_string(index=False))
    print("Saved results/ims_degradation.csv, results/ims_degradation.json, figures/ims_degradation_fit.png")


def make_figure(hi: pd.Series, failure_level: float, path: Path) -> None:
    """Plot HI, alarms and prospective fits; L_f is an incomplete-run proxy."""
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif"]})
    time = hi.index.to_numpy(dtype=float)
    y = hi.to_numpy()
    onset = ALARM_MARKERS["iforest_6"]
    post_len = len(y) - onset
    fig, ax = plt.subplots(figsize=(12, 6.5))
    ax.plot(time, y, color="0.2", lw=1.5, label="EWMA health index")
    ax.axvspan(time[0], time[BASELINE_SNAPSHOTS - 1], color="#9ecae1", alpha=0.35, label="Healthy baseline")
    alarm_colors = {"iforest_6": "#d62728", "rms": "#9467bd", "iforest_5": "#ff7f0e"}
    for name, idx in ALARM_MARKERS.items():
        ax.axvline(time[idx], color=alarm_colors[name], ls=":", lw=1.4, label=f"{name} alarm")
    ax.axhline(failure_level, color="black", ls="--", lw=1.2, label="$L_f$ end-of-record proxy")
    styles = {"linear": ("#1f77b4", "Linear"), "exponential": ("#2ca02c", "Exponential")}
    for frac in CUTOFFS:
        cut = min(post_len - 1, max(2, int(np.ceil(frac * post_len)) - 1))
        local_t = np.arange(cut + 1, dtype=float) * INTERVAL_HOURS
        horizon_local = np.arange(cut, int(post_len * EXTRAPOLATION_HORIZON_MULTIPLIER), dtype=float) * INTERVAL_HOURS
        horizon_global = time[onset] + horizon_local
        for model, fitter in (("linear", fit_linear), ("exponential", fit_exponential)):
            fit = fitter(local_t, y[onset:onset + cut + 1])
            if fit.params is None:
                continue
            pred = fit.predict(horizon_local)
            color, label = styles[model]
            ax.plot(horizon_global, pred, color=color, lw=1.25,
                    ls="-" if frac == CUTOFFS[0] else "--" if frac == CUTOFFS[1] else ":",
                    alpha=0.95, label=f"{label} fit/extrapolation, cutoff {int(frac*100)}%")
            ax.axvline(time[onset + cut], color=color, alpha=0.13, lw=5)
    ax.set(xlabel="Hours since run start", ylabel="Health index (log score, EWMA)",
           title="IMS bearing 1: prospective degradation fits")
    ax.legend(fontsize=8, ncol=2, frameon=True)
    ax.grid(alpha=0.2)
    fig.text(0.5, 0.01, "L_f is the end-of-record level of an incomplete run, not a confirmed failure level.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=PLOT_DPI)
    plt.close(fig)


if __name__ == "__main__":
    main()
