"""Evaluate the Kaggle gearbox files when their raw data and verified manifest exist."""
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
import numpy as np
import pandas as pd
from scipy.signal import hilbert
from scipy.stats import kurtosis, skew
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(ROOT))
from src.detection.models import ForestDetector, MahalanobisDetector
from src.gearbox.real_data import load_windows
from src.gearbox.simulator import GearEvent, GearSimulator

HEALTHY_LABEL = "healthy"
HEALTHY_SCORE_QUANTILE = 0.95
GROUP_SPLIT_SEED = 2026
GROUP_TEST_FRACTION = 0.30
HEALTHY_RECORDINGS_FOR_COLD_START = 3
RF_TREES = 100
BAND_EDGES_FRAC_NYQUIST = ((0.00, 0.10), (0.10, 0.35), (0.35, 1.00))
FEATURE_NAMES = ("rms", "peak", "kurtosis", "skewness", "crest_factor", "band_low", "band_mid",
                 "band_high", "envelope_energy", "gmf", "sideband", "fm4", "sideband_level_factor")
GENERIC_FEATURES = FEATURE_NAMES[:9]
GEAR_FEATURES = FEATURE_NAMES[9:]


def split_recording_indices(groups, test_fraction=GROUP_TEST_FRACTION, seed=GROUP_SPLIT_SEED):
    """Return train/test row indexes with whole recordings kept in one split."""
    groups = np.asarray(groups)
    if len(np.unique(groups)) < 2:
        raise ValueError("at least two recording IDs are required for a grouped split")
    return next(GroupShuffleSplit(n_splits=1, test_size=test_fraction, random_state=seed).split(
        np.zeros((len(groups), 1)), groups=groups))


def feature_row(x, fs, rpm=None, tooth_count=None):
    """Compute generic and gear features; gear frequencies are estimated if undocumented."""
    x = np.asarray(x, dtype=float).reshape(-1)
    if len(x) < 32 or not np.isfinite(x).all() or fs <= 0:
        raise ValueError("feature window must contain at least 32 finite samples and a positive rate")
    centered = x - np.mean(x)
    rms = float(np.sqrt(np.mean(x * x)))
    peak = float(np.max(np.abs(x)))
    spectrum = np.abs(np.fft.rfft(centered))
    frequencies = np.fft.rfftfreq(len(x), 1.0 / fs)
    band_energy = []
    for lower, upper in BAND_EDGES_FRAC_NYQUIST:
        mask = (frequencies >= lower * fs / 2) & (frequencies < upper * fs / 2)
        band_energy.append(float(np.sum(spectrum[mask] ** 2)))
    envelope = np.abs(hilbert(centered))
    envelope_spectrum = np.abs(np.fft.rfft(envelope - np.mean(envelope)))
    envelope_energy = float(np.sum(envelope_spectrum[frequencies <= min(1000.0, fs / 2)] ** 2))
    method = "not_computable"
    if rpm is not None and tooth_count is not None:
        shaft_hz = float(rpm) / 60.0
        mesh_hz = shaft_hz * float(tooth_count)
        method = "documented_speed_and_teeth"
    else:
        low = (frequencies >= 5.0) & (frequencies <= min(100.0, fs * 0.1))
        high = (frequencies >= 120.0) & (frequencies <= fs * 0.49)
        if np.any(low) and np.any(high):
            shaft_hz = float(frequencies[np.flatnonzero(low)[np.argmax(spectrum[low])]])
            mesh_hz = float(frequencies[np.flatnonzero(high)[np.argmax(spectrum[high])]])
            method = "estimated_dominant_spectrum_peaks"
        else:
            shaft_hz = mesh_hz = None
    if shaft_hz and mesh_hz and mesh_hz < fs / 2:
        def amplitude(center, width):
            mask = np.abs(frequencies - center) <= width
            return float(np.max(spectrum[mask])) if np.any(mask) else 0.0
        resolution = fs / len(x)
        gmf = amplitude(mesh_hz, max(resolution, 2.0))
        sideband = sum(amplitude(mesh_hz * harmonic + sign * shaft_hz, max(resolution, 2.0))
                       for harmonic in (1, 2, 3) for sign in (-1, 1))
        samples_per_revolution = int(round(fs / shaft_hz))
        revolutions = len(x) // samples_per_revolution if samples_per_revolution > 0 else 0
        if revolutions >= 2:
            cycles = x[:revolutions * samples_per_revolution].reshape(revolutions, samples_per_revolution)
            phase = np.linspace(0, 1, 128, endpoint=False)
            rows = np.vstack([np.interp(phase, np.linspace(0, 1, samples_per_revolution, endpoint=False), row)
                              for row in cycles])
            residual = rows - rows.mean(axis=0)
            fm4 = float(kurtosis(residual.ravel(), fisher=False, bias=False))
        else:
            fm4 = float("nan")
        slf = sideband / max(gmf, 1e-12)
    else:
        gmf = sideband = fm4 = slf = float("nan")
    values = [rms, peak, float(kurtosis(x, fisher=False, bias=False)), float(skew(x, bias=False)),
              peak / max(rms, 1e-12), *band_energy, envelope_energy, gmf, sideband, fm4, slf]
    return dict(zip(FEATURE_NAMES, values)) | {"shaft_hz": shaft_hz, "mesh_hz": mesh_hz,
                                               "frequency_method": method}


def _matrix(rows, selected=FEATURE_NAMES):
    frame = pd.DataFrame(rows, columns=selected)
    return frame.replace([np.inf, -np.inf], np.nan).fillna(frame.median()).fillna(0.0).to_numpy(float)


def _write_empty_outputs(reason):
    out = ROOT / "results/gearbox_real"
    out.mkdir(parents=True, exist_ok=True)
    for name, fields in (("metrics.csv", ["status", "model", "detection_rate", "false_alarm_rate", "auc", "accuracy", "f1"]),
                         ("per_load.csv", ["status", "load", "model", "detection_rate", "false_alarm_rate", "auc"]),
                         ("confusion.csv", ["status", "model", "true_label", "predicted_label", "count"]),
                         ("ablation.csv", ["status", "feature_group", "accuracy", "f1"])):
        pd.DataFrame([{"status": reason}], columns=fields).to_csv(out / name, index=False)
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.text(.5, .5, "REAL GEARBOX RESULTS NOT RUN\nData unavailable; see docs/KAGGLE_SETUP.md",
            ha="center", va="center", fontsize=13)
    ax.set_axis_off(); fig.savefig(ROOT / "figures/gearbox_real_summary.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    _write_simulated_only_comparison(out)


def _score_metrics(name, truth, scores, threshold):
    predicted = scores > threshold
    binary = np.asarray([label != HEALTHY_LABEL for label in truth], dtype=int)
    auc = roc_auc_score(binary, scores) if len(np.unique(binary)) == 2 else np.nan
    healthy = binary == 0; faulty = binary == 1
    return {"status": "run", "model": name,
            "detection_rate": float(predicted[faulty].mean()) if faulty.any() else np.nan,
            "false_alarm_rate": float(predicted[healthy].mean()) if healthy.any() else np.nan,
            "auc": float(auc), "accuracy": np.nan, "f1": np.nan}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=0, help="limit loaded windows; 0 means all")
    args = parser.parse_args()
    try:
        windows = list(load_windows(sample=args.sample))
    except (FileNotFoundError, ValueError) as exc:
        reason = f"not run: data unavailable ({exc})"
        _write_empty_outputs(reason)
        print(reason)
        return 0
    if not windows:
        _write_empty_outputs("not run: manifest contains no complete windows")
        print("not run: manifest contains no complete windows")
        return 0
    rows = [feature_row(window.samples, window.metadata["sampling_rate_hz"],
                        window.metadata["shaft_speed_rpm"], window.metadata["tooth_count"])
            for window in windows]
    frame = pd.DataFrame([window.metadata for window in windows]); frame["condition"] = [w.label for w in windows]
    frame["features"] = rows
    x = _matrix(rows)
    groups = frame["recording_id"].to_numpy(); labels = frame["condition"].to_numpy()
    unique_groups = np.unique(groups)
    if len(unique_groups) < 3 or HEALTHY_LABEL not in set(labels):
        _write_empty_outputs("not run: at least three recordings and a healthy class are required")
        print("not run: at least three recordings and a healthy class are required")
        return 0
    train_idx, test_idx = split_recording_indices(groups)
    train_healthy = train_idx[labels[train_idx] == HEALTHY_LABEL]
    if len(np.unique(groups[train_healthy])) < 1 or not np.any(labels[test_idx] != HEALTHY_LABEL):
        _write_empty_outputs("not run: grouped split has no healthy baseline or held-out fault recording")
        return 0
    # Use only the first few healthy training recordings for cold-start calibration.
    fit_groups = np.unique(groups[train_healthy])[:HEALTHY_RECORDINGS_FOR_COLD_START]
    fit_idx = train_healthy[np.isin(groups[train_healthy], fit_groups)]
    outputs = ROOT / "results/gearbox_real"; outputs.mkdir(parents=True, exist_ok=True)
    metric_rows = []; confusion_rows = []; per_load_rows = []; ablation_rows = []
    plot_scores = None; plot_threshold = None
    detector_specs = [("isolation_forest", ForestDetector()), ("mahalanobis", MahalanobisDetector())]
    for name, detector in detector_specs:
        detector.fit(x[fit_idx]); baseline_scores = detector.score(x[fit_idx]); scores = detector.score(x[test_idx])
        threshold = float(np.quantile(baseline_scores, HEALTHY_SCORE_QUANTILE))
        if name == "isolation_forest":
            plot_scores = scores; plot_threshold = threshold
        record = _score_metrics(name, labels[test_idx], scores, threshold); record["threshold"] = threshold
        metric_rows.append(record)
        for load, load_idx in frame.iloc[test_idx].groupby("load").groups.items():
            locations = np.asarray([index for index, global_idx in enumerate(test_idx) if global_idx in load_idx])
            metric = _score_metrics(name, labels[test_idx][locations], scores[locations], threshold)
            per_load_rows.append({"status": "run", "load": load, "model": name,
                                  "detection_rate": metric["detection_rate"],
                                  "false_alarm_rate": metric["false_alarm_rate"], "auc": metric["auc"]})
        pred = np.where(scores > threshold, "faulty", HEALTHY_LABEL)
        unique_rows, counts = np.unique(np.column_stack([np.where(labels[test_idx] == HEALTHY_LABEL,
                                    HEALTHY_LABEL, "faulty"), pred]), axis=0, return_counts=True)
        for (truth, guessed), count in zip(unique_rows, counts):
            confusion_rows.append({"status": "run", "model": name, "true_label": truth,
                                   "predicted_label": guessed, "count": int(count)})
    rms_train = np.asarray([row["rms"] for row in rows])[fit_idx]
    rms_test = np.asarray([row["rms"] for row in rows])[test_idx]
    rms_limit = float(np.quantile(rms_train, HEALTHY_SCORE_QUANTILE))
    metric_rows.append(_score_metrics("rms_threshold", labels[test_idx], rms_test, rms_limit) | {"threshold": rms_limit})
    # Supervised and ablation rows share the same recording-group split.
    binary_train = np.where(labels[train_idx] == HEALTHY_LABEL, HEALTHY_LABEL, "faulty")
    binary_test = np.where(labels[test_idx] == HEALTHY_LABEL, HEALTHY_LABEL, "faulty")
    groups_test = groups[test_idx]
    for group, columns in (("generic_statistics_only", GENERIC_FEATURES),
                           ("gear_indicators_only", GEAR_FEATURES), ("both", FEATURE_NAMES)):
        chosen = [FEATURE_NAMES.index(item) for item in columns]
        classifier = make_pipeline(StandardScaler(), RandomForestClassifier(n_estimators=RF_TREES,
                                        random_state=GROUP_SPLIT_SEED, class_weight="balanced"))
        classifier.fit(x[train_idx][:, chosen], binary_train)
        predicted = classifier.predict(x[test_idx][:, chosen])
        ablation_rows.append({"status": "run", "feature_group": group,
                              "accuracy": accuracy_score(binary_test, predicted),
                              "f1": f1_score(binary_test, predicted, pos_label="faulty", zero_division=0)})
        if group == "both":
            metric_rows.append({"status": "run", "model": "supervised_random_forest",
                                "accuracy": accuracy_score(binary_test, predicted),
                                "f1": f1_score(binary_test, predicted, pos_label="faulty", zero_division=0),
                                "detection_rate": np.mean(predicted[binary_test == "faulty"] == "faulty") if np.any(binary_test == "faulty") else np.nan,
                                "false_alarm_rate": np.mean(predicted[binary_test == HEALTHY_LABEL] == "faulty") if np.any(binary_test == HEALTHY_LABEL) else np.nan,
                                "auc": np.nan, "threshold": np.nan})
            unique_rows, counts = np.unique(np.column_stack([binary_test, predicted]), axis=0, return_counts=True)
            for (truth, guessed), count in zip(unique_rows, counts):
                confusion_rows.append({"status": "run", "model": "supervised_random_forest",
                                       "true_label": truth, "predicted_label": guessed, "count": int(count)})
    pd.DataFrame(metric_rows).to_csv(outputs / "metrics.csv", index=False)
    pd.DataFrame(per_load_rows, columns=["status", "load", "model", "detection_rate", "false_alarm_rate", "auc"]).to_csv(outputs / "per_load.csv", index=False)
    pd.DataFrame(confusion_rows).to_csv(outputs / "confusion.csv", index=False)
    pd.DataFrame(ablation_rows).to_csv(outputs / "ablation.csv", index=False)
    _write_feature_comparison(outputs, frame, rows)
    _plot_real_summary(windows, labels, test_idx, plot_scores, plot_threshold)
    print(f"Processed {len(windows)} REAL windows; held-out recordings: {len(np.unique(groups_test))}")


def _write_feature_comparison(outputs, frame, rows):
    h, f = _simulated_chip_pair()
    comparison = []
    for key in FEATURE_NAMES:
        sim_ratio = float(f[key] / max(abs(h[key]), 1e-12)) if np.isfinite(f[key]) and np.isfinite(h[key]) else np.nan
        healthy_rows = [item[key] for item, condition in zip(rows, frame["condition"]) if condition == HEALTHY_LABEL]
        faulty_rows = [item[key] for item, condition in zip(rows, frame["condition"]) if condition != HEALTHY_LABEL]
        real_ratio = (float(np.nanmedian(faulty_rows) / max(abs(np.nanmedian(healthy_rows)), 1e-12))
                      if healthy_rows and faulty_rows else np.nan)
        comparison.append({"feature": key, "real_ratio": real_ratio, "simulated_ratio": sim_ratio,
                           "real_direction": "higher" if real_ratio > 1 else "lower" if real_ratio < 1 else "unavailable",
                           "simulated_direction": "higher" if sim_ratio > 1 else "lower" if sim_ratio < 1 else "unchanged"})
    pd.DataFrame(comparison).to_csv(outputs / "simulated_comparison.csv", index=False)


def _simulated_chip_pair():
    healthy = next(GearSimulator(1, seed=10).stream())
    faulty = next(GearSimulator(1, events=[GearEvent("tooth_crack_or_chip", 0, 1, 1.0)], seed=10).stream())
    return (feature_row(healthy["samples"], 20_000, healthy["rpm"], 24),
            feature_row(faulty["samples"], 20_000, faulty["rpm"], 24))


def _write_simulated_only_comparison(outputs):
    healthy, faulty = _simulated_chip_pair()
    rows = []
    for key in FEATURE_NAMES:
        ratio = float(faulty[key] / max(abs(healthy[key]), 1e-12)) if np.isfinite(faulty[key]) and np.isfinite(healthy[key]) else np.nan
        rows.append({"feature": key, "real_ratio": np.nan, "simulated_ratio": ratio,
                     "real_direction": "not run: data unavailable",
                     "simulated_direction": "higher" if ratio > 1 else "lower" if ratio < 1 else "unavailable"})
    pd.DataFrame(rows).to_csv(outputs / "simulated_comparison.csv", index=False)


def _plot_real_summary(windows, labels, test_idx, scores, threshold):
    healthy_index = next((i for i, label in enumerate(labels) if label == HEALTHY_LABEL), None)
    faulty_index = next((i for i, label in enumerate(labels) if label != HEALTHY_LABEL), None)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for index, label in ((healthy_index, "healthy"), (faulty_index, "faulty")):
        if index is None: continue
        window = windows[index]; x = window.samples - np.mean(window.samples)
        spectrum = np.abs(np.fft.rfft(x)); freq = np.fft.rfftfreq(len(x), 1.0 / window.metadata["sampling_rate_hz"])
        axes[0].plot(freq, spectrum, label=f"{label}: {window.metadata['recording_id']}", alpha=.8)
        details = feature_row(window.samples, window.metadata["sampling_rate_hz"],
                              window.metadata["shaft_speed_rpm"], window.metadata["tooth_count"])
        if details["mesh_hz"] is not None and details["mesh_hz"] < freq[-1]:
            axes[0].axvline(details["mesh_hz"], color="tab:red", alpha=.5, linestyle="--")
            if details["shaft_hz"] is not None:
                for side in (details["mesh_hz"] - details["shaft_hz"], details["mesh_hz"] + details["shaft_hz"]):
                    axes[0].axvline(side, color="tab:orange", alpha=.35, linestyle=":")
    axes[0].set_xlim(0, min(2000, max(w.metadata["sampling_rate_hz"] for w in windows[:2]) / 2))
    axes[0].set_xlabel("Frequency (Hz)"); axes[0].set_ylabel("FFT magnitude"); axes[0].legend()
    axes[0].set_title("REAL gearbox spectrum; frequency markers require verified geometry", fontfamily="serif")
    if scores is not None:
        test_groups = np.asarray([windows[index].metadata["recording_id"] for index in test_idx])
        test_labels = labels[test_idx]
        faulty = np.flatnonzero(test_labels != HEALTHY_LABEL)
        selected_group = test_groups[faulty[0]] if len(faulty) else test_groups[0]
        selected = test_groups == selected_group
        axes[1].plot(np.arange(int(selected.sum())), scores[selected], linewidth=.8)
        axes[1].axhline(threshold, color="tab:red", linestyle="--", label="healthy training threshold")
        axes[1].set_title(f"Held-out score over recording {selected_group}", fontfamily="serif"); axes[1].legend()
    else:
        axes[1].text(.5, .5, "No held-out detection scores", ha="center", va="center")
    axes[1].set_xlabel("Held-out window index"); axes[1].set_ylabel("Anomaly score")
    fig.tight_layout(); fig.savefig(ROOT / "figures/gearbox_real_summary.png", dpi=300); plt.close(fig)


def _plot_placeholder(title, message):
    fig, ax = plt.subplots(figsize=(9, 4)); ax.set_title(title, fontfamily="serif")
    ax.text(.5, .5, message, ha="center", va="center", fontfamily="serif", transform=ax.transAxes)
    ax.set_axis_off(); fig.savefig(ROOT / "figures/gearbox_real_summary.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
