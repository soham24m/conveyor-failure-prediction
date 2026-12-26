"""Explainable RCA check on three windows from the single available IMS run."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data.loader import load_run  # noqa: E402
from rca.diagnose import diagnose  # noqa: E402
from rca.signatures import (HARMONICS, defect_frequencies,
                            envelope_spectrum, healthy_reference)  # noqa: E402

DATA_DIR = ROOT / "data/ims/2nd_test"  # The only real run available in this project.
WINDOW_SIZE = 5  # Average five consecutive valid snapshots per requested window.
BASELINE_START = 50  # Early reference window remains inside the first 135 snapshots.
ALARM_INDEX = 627  # Existing iforest_6 first alarm snapshot index.
FINAL_WINDOW_END = 967  # Exclusive end based on the 967 valid snapshots in this checkout.
FIGURE_DPI = 300  # Keep the real-data diagnostic figure readable when shared.


def main() -> None:
    files, _, signals = load_run(DATA_DIR)
    first_channel = signals[:, :, 0]
    if len(files) < FINAL_WINDOW_END:
        raise ValueError(f"Expected {FINAL_WINDOW_END} valid snapshots, found {len(files)}")
    baseline_windows = [np.mean(first_channel[index:index + WINDOW_SIZE], axis=0)
                        for index in range(BASELINE_START, BASELINE_START + WINDOW_SIZE)]
    reference = healthy_reference(baseline_windows, rpm=2000.0)
    specs = {"early_baseline": BASELINE_START, "iforest_6_alarm": ALARM_INDEX,
             "last_valid": FINAL_WINDOW_END - WINDOW_SIZE}
    windows = {}
    diagnoses = {}
    for name, start in specs.items():
        window = np.mean(first_channel[start:start + WINDOW_SIZE], axis=0)
        windows[name] = window
        diagnoses[name] = diagnose(window, rpm=2000.0, healthy_reference=reference)
    recalled_fact = "outer-race failure on bearing 1 in 2nd_test (UNVERIFIED, verify against the readme)"
    last_cause = diagnoses["last_valid"]["likely_cause"]
    alarm_cause = diagnoses["iforest_6_alarm"]["likely_cause"]
    if last_cause == "outer_race" or alarm_cause == "outer_race":
        consistency = "consistent with the recalled readme fact, which is UNVERIFIED and must be verified against the readme"
    elif "inconclusive" in {last_cause, alarm_cause}:
        consistency = "inconclusive relative to the recalled readme fact, which is UNVERIFIED and must be verified against the readme"
    else:
        consistency = "inconsistent with the recalled readme fact, which is UNVERIFIED and must be verified against the readme"
    output = {"label": "REAL IMS observation", "run": "2nd_test", "valid_snapshots": len(files),
              "channel_used": "first numeric channel; physical bearing mapping UNVERIFIED",
              "window_method": f"mean signal of {WINDOW_SIZE} consecutive snapshots",
              "windows": {name: {"start_index": start, "end_index_inclusive": start + WINDOW_SIZE - 1,
                                 "diagnosis": diagnoses[name]} for name, start in specs.items()},
              "recalled_readme_fact": recalled_fact, "consistency_statement": consistency,
              "limitation": "One bearing channel in one run, with no independently verified fault labels. This check is not validation."}
    out = ROOT / "results/rca"
    out.mkdir(parents=True, exist_ok=True)
    (out / "real_ims_rca.json").write_text(json.dumps(output, indent=2) + "\n")
    plot_envelopes(windows, ROOT / "figures/rca_real_envelope.png")
    for name, result in diagnoses.items():
        print(f"{name} window, snapshots {specs[name]}–{specs[name] + WINDOW_SIZE - 1}")
        print("likely cause:", result["likely_cause"])
        for cause in result["ranked"][:3]:
            print(f"  {cause['cause']}: {cause['score']:.3f} — {cause['evidence']}")
    print("\n", consistency)


def plot_envelopes(windows: dict[str, np.ndarray], path: Path) -> None:
    """Plot real IMS envelope spectra with geometry-derived harmonics marked."""
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif"]})
    fig, ax = plt.subplots(figsize=(12, 6))
    for name, signal in windows.items():
        freq, spectrum = envelope_spectrum(signal)
        mask = freq <= 1000
        ax.plot(freq[mask], spectrum[mask], lw=0.8, label=name)
    geometry = defect_frequencies(2000.0)
    colors = {"bpfo": "#d62728", "bpfi": "#1f77b4", "bsf": "#2ca02c", "ftf": "#9467bd"}
    for family in colors:
        multiplier = 2 if family == "bsf" else 1
        for harmonic in HARMONICS:
            line = geometry[family] * multiplier * harmonic
            if line <= 1000:
                label = f"2xBSF {harmonic}x" if family == "bsf" else f"{family.upper()} {harmonic}x"
                ax.axvline(line, color=colors[family], ls="--", alpha=0.38,
                           label=label if harmonic == 1 else None)
    ax.set(xlabel="Envelope frequency (Hz)", ylabel="Envelope spectrum magnitude",
           title="REAL IMS bearing 1 channel envelope spectra (mapping UNVERIFIED)", xlim=(0, 1000))
    ax.legend(ncol=3, fontsize=8)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=FIGURE_DPI)
    plt.close(fig)


if __name__ == "__main__":
    main()
