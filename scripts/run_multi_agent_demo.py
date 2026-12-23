"""Run the real-channel coordinator demo and synthetic leakage sweep."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agents.coordinator import BASELINE_COUNT, BearingAgent, Coordinator  # noqa: E402
from agents.leakage_simulation import run_sweep  # noqa: E402
from data.loader import timestamp_from_name  # noqa: E402

EXPECTED_ROWS = 20480  # IMS snapshots contain 20,480 vibration samples per channel.
CHANNEL_COUNT = 4  # This extracted 2nd_test run has four numeric channels.
DATA_DIR = ROOT / "data/ims/2nd_test"  # Raw measurements remain local and git-ignored.
OUTPUT_DIR = ROOT / "results/multi_agent"  # Derived demonstration outputs only.


def read_channel_rms() -> tuple[list[str], np.ndarray]:
    """Stream valid IMS files and calculate one RMS value per channel per file."""
    if not DATA_DIR.exists():
        raise FileNotFoundError(f"IMS data folder not found: {DATA_DIR}")
    paths = sorted((p for p in DATA_DIR.iterdir() if p.is_file() and not p.name.startswith(".")),
                   key=timestamp_from_name)
    names, rows = [], []
    for path in paths:
        values = pd.read_csv(path, sep="\t", header=None).to_numpy(dtype=float)
        if values.shape != (EXPECTED_ROWS, CHANNEL_COUNT) or not np.isfinite(values).all():
            continue
        names.append(path.name)
        rows.append(np.sqrt(np.mean(values * values, axis=0)))
    if len(rows) <= BASELINE_COUNT:
        raise ValueError(f"Not enough valid four-channel snapshots for the {BASELINE_COUNT}-file baseline")
    return names, np.asarray(rows)


def main() -> None:
    names, rms = read_channel_rms()
    agents = [BearingAgent(f"channel_{channel + 1}").run(rms[:, channel])
              for channel in range(CHANNEL_COUNT)]
    decisions = Coordinator().decide(agents)
    independent = [{"channel": result.channel, "first_alarm_index": result.first_alarm_index,
                    "first_alarm_timestamp": names[result.first_alarm_index] if result.first_alarm_index is not None else None,
                    "valid_snapshots": len(names)} for result in agents]
    counts = pd.Series([d for d in decisions if d is not None]).value_counts().to_dict()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "ims_channel_agents.json").write_text(json.dumps({
        "data_note": "One IMS run; four columns are called channels because physical bearing mapping and fault labels are not verified here.",
        "valid_snapshots": len(names), "baseline_snapshots": 135,
        "independent_agents": independent,
        "coordinator_candidate_counts": counts,
        "coordinator_note": "Candidate ranking only; no ground-truth fault-source labels are available.",
    }, indent=2) + "\n")
    sweep = run_sweep()
    sweep.to_csv(OUTPUT_DIR / "synthetic_leakage_sweep.csv", index=False)
    print("Independent channel agents:")
    print(pd.DataFrame(independent).to_string(index=False))
    print("\nCoordinator candidate channel counts (not verified source labels):")
    print(json.dumps(counts, indent=2))
    print("\nSynthetic neighbor-leakage sweep:")
    print(sweep.to_string(index=False))
    print("\nSaved results/multi_agent/ims_channel_agents.json and results/multi_agent/synthetic_leakage_sweep.csv")


if __name__ == "__main__":
    main()
