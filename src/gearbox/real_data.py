"""Explicit-manifest loader for the Kaggle PHM 2009 gearbox CSV files.

Raw Kaggle files stay under ignored ``data/gearbox/``. The manifest is required
because the public card does not state sampling rate, condition per file, or
load; this loader will not infer those values from filenames.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import csv

import numpy as np
import pandas as pd

DATASET_ID = "hetarthchopra/gearbox-fault-detection-dataset-phm-2009-nasa"
DATA_ROOT = Path("data/gearbox")
MANIFEST_NAME = "metadata.csv"
DEFAULT_WINDOW_S = 1.0
DEFAULT_SAMPLE_LIMIT = 0  # Zero means all windows.
REQUIRED_MANIFEST_COLUMNS = {"file", "recording_id", "condition", "sampling_rate_hz", "accel_column"}


@dataclass(frozen=True)
class GearboxWindow:
    samples: np.ndarray
    label: str
    metadata: dict


def load_windows(root: str | Path = DATA_ROOT, window_s: float = DEFAULT_WINDOW_S,
                 sample: int = DEFAULT_SAMPLE_LIMIT):
    """Yield 1 s windows with metadata supplied in ``metadata.csv``.

    The metadata file must map each recording to a condition and sample rate.
    ``load`` defaults to ``not stated``; rpm and tooth count are optional and
    are used only if the source documentation explicitly reports them.
    """
    root = Path(root)
    manifest_path = root / MANIFEST_NAME
    if not root.is_dir():
        raise FileNotFoundError(f"Gearbox data directory is absent: {root}")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Verified dataset metadata manifest is absent: {manifest_path}")
    if window_s <= 0 or sample < 0:
        raise ValueError("window_s must be positive and sample must be non-negative")
    with manifest_path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if rows and not REQUIRED_MANIFEST_COLUMNS.issubset(rows[0]):
        missing = sorted(REQUIRED_MANIFEST_COLUMNS - set(rows[0]))
        raise ValueError(f"metadata.csv is missing columns: {', '.join(missing)}")
    emitted = 0
    for row in sorted(rows, key=lambda item: item["file"]):
        path = root / row["file"]
        if not path.is_file():
            raise FileNotFoundError(f"Manifest file is absent: {path}")
        fs = float(row["sampling_rate_hz"])
        count = int(round(fs * window_s))
        if fs <= 0 or count < 32:
            raise ValueError(f"Invalid rate/window for {path.name}")
        frame = pd.read_csv(path)
        column = row["accel_column"]
        if column not in frame.columns:
            raise ValueError(f"Column {column!r} not found in {path.name}")
        signal = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
        signal = signal[np.isfinite(signal)]
        for start in range(0, len(signal) - count + 1, count):
            metadata = {"recording_id": row["recording_id"], "load": row.get("load") or "not stated",
                        "condition": row["condition"], "file": row["file"], "start_sample": start,
                        "sampling_rate_hz": fs,
                        "shaft_speed_rpm": _optional_float(row.get("shaft_speed_rpm")),
                        "tooth_count": _optional_float(row.get("tooth_count")),
                        "label": "REAL"}
            yield GearboxWindow(signal[start:start + count], row["condition"], metadata)
            emitted += 1
            if sample and emitted >= sample:
                return


def _optional_float(value: str | None) -> float | None:
    if value is None or not value.strip() or value.strip().lower() == "not stated":
        return None
    return float(value)
