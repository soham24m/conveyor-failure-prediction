import numpy as np
import pandas as pd

from scripts.run_gearbox_real import FEATURE_NAMES, feature_row, split_recording_indices
from src.gearbox.real_data import load_windows


def test_gearbox_loader_reads_verified_manifest_and_emits_labelled_windows(tmp_path):
    data = tmp_path / "gearbox"
    data.mkdir()
    t = np.arange(80) / 40
    pd.DataFrame({"Input Side Accelerometer": np.sin(2 * np.pi * 5 * t),
                  "Output side Accelerometer": np.zeros_like(t),
                  "Tachometer Reading": np.ones_like(t)}).to_csv(data / "Run_1.csv", index=False)
    pd.DataFrame([{"file": "Run_1.csv", "recording_id": "rec-1", "condition": "healthy",
                   "sampling_rate_hz": 40, "accel_column": "Input Side Accelerometer", "load": "low"}]
                 ).to_csv(data / "metadata.csv", index=False)
    windows = list(load_windows(data, window_s=1, sample=1))
    assert len(windows) == 1
    assert windows[0].samples.shape == (40,)
    assert windows[0].label == "healthy"
    assert windows[0].metadata["recording_id"] == "rec-1"
    assert windows[0].metadata["load"] == "low"


def test_recording_split_has_no_overlap():
    groups = np.repeat(["run-a", "run-b", "run-c", "run-d"], 5)
    train, test = split_recording_indices(groups, test_fraction=.25, seed=12)
    assert not (set(groups[train]) & set(groups[test]))


def test_real_feature_extractor_returns_required_generic_and_gear_values():
    fs = 2000
    t = np.arange(fs) / fs
    x = np.sin(2 * np.pi * 20 * t) + .2 * np.sin(2 * np.pi * 400 * t)
    result = feature_row(x, fs, rpm=1200, tooth_count=20)
    assert set(FEATURE_NAMES).issubset(result)
    assert result["frequency_method"] == "documented_speed_and_teeth"
    assert result["mesh_hz"] == 400
