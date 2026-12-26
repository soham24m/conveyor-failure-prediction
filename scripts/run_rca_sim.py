"""Run SIMULATED bearing signature and rule-based root-cause experiments."""
from __future__ import annotations

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data.simulator import simulate_bearing_window  # noqa: E402
from rca.diagnose import diagnose  # noqa: E402
from rca.signatures import healthy_reference  # noqa: E402

CAUSES = ("healthy", "outer_race", "inner_race", "roller", "impact", "lubrication_loss", "overload")
SEVERITIES = {"low": 0.35, "medium": 1.0, "high": 2.0}  # Assumed fault scales for the synthetic sweep.
RUNS_PER_CASE = 20  # Required seeded trials for each cause and severity.
BASELINE_WINDOWS = 5  # Number of independent healthy reference windows per trial.
SAMPLE_COUNT = 20_000  # Use one second windows at the shared 20 kHz project rate.
RANDOM_SEED = 20261226  # Reproducible seed base for every synthetic case.
FIGURE_DPI = 300  # Requested confusion figure resolution.


def main() -> None:
    (ROOT / "results/rca").mkdir(parents=True, exist_ok=True)
    (ROOT / "figures").mkdir(parents=True, exist_ok=True)
    all_rows = []
    for cause_index, cause in enumerate(CAUSES):
        severity_names = tuple(SEVERITIES)
        for severity_name in severity_names:
            severity = 0.0 if cause == "healthy" else SEVERITIES[severity_name]
            for trial in range(RUNS_PER_CASE):
                seed = RANDOM_SEED + cause_index * 10_000 + trial * 31 + len(all_rows)
                refs = [simulate_bearing_window("healthy", seed=seed + 1000 + j,
                                                samples=SAMPLE_COUNT)[0]
                        for j in range(BASELINE_WINDOWS)]
                reference = healthy_reference(refs, rpm=2000.0)
                window, truth = simulate_bearing_window(cause, severity=severity,
                                                        samples=SAMPLE_COUNT, seed=seed)
                result = diagnose(window, rpm=truth["rpm"], healthy_reference=reference,
                                  twin_state="progressive_degradation" if truth["progressive"] else None)
                ranked = [item["cause"] for item in result["ranked"]]
                all_rows.append({"label": "SIMULATED", "cause": cause, "severity": severity_name,
                                 "trial": trial, "predicted": result["likely_cause"],
                                 "top2": cause in ranked[:2], "top1": result["likely_cause"] == cause,
                                 "inconclusive": result["likely_cause"] == "inconclusive",
                                 "top_ranked": ranked[0], "score": result["ranked"][0]["score"],
                                 "evidence": result["ranked"][0]["evidence"]})
    detail = pd.DataFrame(all_rows)
    detail.to_csv(ROOT / "results/rca/sim_trials.csv", index=False)
    metrics = (detail.groupby(["cause", "severity"], sort=False)
               .agg(runs=("trial", "count"), top1_accuracy=("top1", "mean"),
                    top2_accuracy=("top2", "mean"), inconclusive_fraction=("inconclusive", "mean"))
               .reset_index())
    metrics["label"] = "SIMULATED"
    metrics.to_csv(ROOT / "results/rca/sim_metrics.csv", index=False)
    confusion = pd.crosstab(detail["cause"], detail["predicted"], dropna=False)
    confusion["label"] = "SIMULATED"
    confusion.to_csv(ROOT / "results/rca/sim_confusion.csv")
    plot_confusion(confusion, ROOT / "figures/rca_confusion.png")
    print("SIMULATED RCA accuracy by cause and severity")
    print(metrics.to_string(index=False))
    print("\nSIMULATED confusion matrix")
    print(confusion.to_string())


def plot_confusion(confusion: pd.DataFrame, path: Path) -> None:
    """Save SIMULATED confusion matrix as a serif 300 dpi figure."""
    plot_values = confusion.drop(columns=["label"], errors="ignore")
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif"]})
    fig, ax = plt.subplots(figsize=(9, 7))
    image = ax.imshow(plot_values.to_numpy(dtype=float), cmap="Blues")
    ax.set_xticks(np.arange(len(plot_values.columns)), labels=plot_values.columns, rotation=35, ha="right")
    ax.set_yticks(np.arange(len(plot_values.index)), labels=plot_values.index)
    ax.set_xlabel("Predicted cause")
    ax.set_ylabel("Injected cause")
    ax.set_title("SIMULATED bearing root-cause confusion")
    for row in range(plot_values.shape[0]):
        for col in range(plot_values.shape[1]):
            ax.text(col, row, str(plot_values.iloc[row, col]), ha="center", va="center")
    fig.colorbar(image, ax=ax, label="Run count")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=FIGURE_DPI)
    plt.close(fig)


if __name__ == "__main__":
    main()
