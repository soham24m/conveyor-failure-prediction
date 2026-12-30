"""Replay an artificial healthy-to-faulty join through the existing GearTwin."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "results/mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(ROOT))
from scripts.run_gearbox_real import feature_row
from src.gearbox.real_data import load_windows
from src.gearbox.twin import GearTwin

HEALTHY_LABEL = "healthy"
DEFAULT_SAMPLE_LIMIT = 0
JOIN_LABEL = "SEMI-SYNTHETIC"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=DEFAULT_SAMPLE_LIMIT)
    args = parser.parse_args()
    output = ROOT / "results/gearbox_real"; output.mkdir(parents=True, exist_ok=True)
    try:
        windows = list(load_windows(sample=args.sample))
    except (FileNotFoundError, ValueError) as exc:
        pd.DataFrame(columns=["status", "time", "source_condition", "state", "label", "recording_id"]).to_csv(
            output / "twin_log.csv", index=False)
        fig, ax = plt.subplots(figsize=(8, 3)); ax.set_axis_off()
        ax.text(.5, .5, f"SEMI-SYNTHETIC twin replay not run\n{exc}", ha="center", va="center", fontfamily="serif")
        fig.savefig(ROOT / "figures/gearbox_real_twin_timeline.png", dpi=300, bbox_inches="tight"); plt.close(fig)
        print(f"not run: data unavailable ({exc})")
        return 0
    healthy = sorted((w for w in windows if w.label.lower() == HEALTHY_LABEL), key=lambda w: w.metadata["recording_id"])
    faulty = sorted((w for w in windows if w.label.lower() != HEALTHY_LABEL), key=lambda w: w.metadata["recording_id"])
    if not healthy or not faulty:
        print("not run: a healthy and faulty recording are both required in the verified manifest")
        return 0
    twin = GearTwin(); rows = []; time_s = 0.0
    # The artificial join is explicit in every output row; timestamps are made contiguous.
    for source in (healthy, faulty):
        for window in source:
            details = feature_row(window.samples, window.metadata["sampling_rate_hz"],
                                  window.metadata["shaft_speed_rpm"], window.metadata["tooth_count"])
            state = twin.ingest({"t": time_s, "rpm": window.metadata["shaft_speed_rpm"] or
                                 (details["shaft_hz"] * 60 if details["shaft_hz"] else 0.0),
                                 "feature_values": {key: details[key] for key in
                                     ("gmf", "sideband", "fm4", "sideband_level_factor")}})
            rows.append({"status": "run", "time": time_s, "source_condition": window.label,
                         "state": state["state"], "health_index": state["health_index"],
                         "label": JOIN_LABEL, "recording_id": window.metadata["recording_id"]})
            time_s += 1.0
    frame = pd.DataFrame(rows); frame.to_csv(output / "twin_log.csv", index=False)
    active = frame[frame["state"].isin(["transient_event", "progressive_degradation", "failed"])]
    first = float(active["time"].iloc[0]) if len(active) else None
    print(f"SEMI-SYNTHETIC join: first non-healthy at {first}; final state {frame['state'].iloc[-1]}")
    fig, ax = plt.subplots(figsize=(10, 3.5)); ax.step(frame["time"], frame["state"].astype("category").cat.codes, where="post")
    ax.set_yticks(range(len(frame["state"].astype("category").cat.categories)), frame["state"].astype("category").cat.categories)
    ax.set_xlabel("Artificial joined time (s)"); ax.set_title("GearTwin replay: REAL windows, SEMI-SYNTHETIC join", fontfamily="serif")
    if len(healthy): ax.axvline(len(healthy), color="tab:red", linestyle="--", label="artificial recording join")
    ax.legend(); fig.tight_layout(); fig.savefig(ROOT / "figures/gearbox_real_twin_timeline.png", dpi=300); plt.close(fig)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
