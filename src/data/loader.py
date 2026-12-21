"""Load timestamped IMS-style tab-separated vibration snapshots."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re

import numpy as np
import pandas as pd


def timestamp_from_name(path: Path) -> datetime:
    """Parse IMS names such as 2003.11.25.12.06.24 as timestamps."""
    match = re.search(r"\d{4}\.\d{2}\.\d{2}\.\d{2}\.\d{2}\.\d{2}", path.name)
    if not match:
        raise ValueError(f"No IMS timestamp found in filename: {path.name}")
    return datetime.strptime(match.group(), "%Y.%m.%d.%H.%M.%S")


def load_run(folder: str | Path, expected_rows: int = 20480) -> tuple[list[Path], list[datetime], np.ndarray]:
    """Read valid 4- or 8-column TSV snapshots, ordered by filename time.

    Bad files are skipped and returned separately through ``inspect_run``;
    use strict=True there to collect diagnostics before choosing a policy.
    """
    paths = sorted(Path(folder).iterdir(), key=timestamp_from_name)
    signals = []
    kept = []
    for path in paths:
        frame = pd.read_csv(path, sep="\t", header=None)
        values = frame.to_numpy(dtype=float)
        if values.shape[0] != expected_rows or values.shape[1] not in (4, 8):
            continue
        if not np.isfinite(values).all():
            continue
        signals.append(values)
        kept.append(path)
    if not signals:
        raise ValueError(f"No valid {expected_rows}-row, 4/8-column TSV files in {folder}")
    return kept, [timestamp_from_name(p) for p in kept], np.stack(signals)


def inspect_run(folder: str | Path, expected_rows: int = 20480) -> dict:
    """Summarize timeline, schema, gaps, and malformed files in one folder."""
    paths = sorted(Path(folder).iterdir(), key=lambda p: timestamp_from_name(p))
    times, bad, schemas = [], [], []
    for path in paths:
        try:
            frame = pd.read_csv(path, sep="\t", header=None)
            shape = frame.shape
            if shape[0] != expected_rows or shape[1] not in (4, 8) or not np.isfinite(frame.to_numpy(dtype=float)).all():
                raise ValueError(f"unexpected shape or non-numeric values: {shape}")
            times.append(timestamp_from_name(path))
            schemas.append(shape[1])
        except Exception as exc:
            bad.append({"file": path.name, "reason": str(exc)})
    gaps = [(b-a).total_seconds() for a, b in zip(times, times[1:])]
    return {"file_count": len(paths), "valid_count": len(times), "columns": sorted(set(schemas)),
            "first_timestamp": times[0].isoformat() if times else None,
            "last_timestamp": times[-1].isoformat() if times else None,
            "gaps_seconds": gaps, "bad_files": bad}
