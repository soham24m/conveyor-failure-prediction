"""Run the documented synthetic pipeline; all outputs are SIMULATED."""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data.simulator import simulate_run
from src.features.bearing import FEATURE_NAMES, feature_matrix
from src.detection.models import MahalanobisDetector, alarm_index, baseline_threshold
from src.rul.estimate import estimate_rul


def main():
    out = ROOT / "results/simulated"; out.mkdir(parents=True, exist_ok=True)
    signals = simulate_run()
    x = feature_matrix(signals)
    rows = []
    for fraction in (.10, .15, .20, .30, .40):
        detector = MahalanobisDetector().fit(x[:max(2, int(len(x)*fraction))])
        scores = detector.score(x)
        n, threshold = baseline_threshold(scores, fraction)
        alarm = alarm_index(scores, threshold, 5)
        rows.append({"result_status": "SIMULATED", "baseline_fraction": fraction,
                     "baseline_files": n, "threshold_d2": threshold, "first_alarm_index": alarm})
    pd.DataFrame(rows).to_csv(out/"baseline_sweep.csv", index=False)
    (out/"README.md").write_text("SIMULATED teaching run. These values come only from src/data/simulator.py; they are not IMS or machine measurements.\n")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__": main()
