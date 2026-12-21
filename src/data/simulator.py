"""Small deterministic bearing degradation simulator for pipeline teaching."""
from __future__ import annotations

import numpy as np


def simulate_run(files: int = 80, samples: int = 20480, fs: float = 20_000,
                 fault_start: int = 48, seed: int = 2026) -> np.ndarray:
    """Return (files, samples, 4) synthetic accelerometer snapshots."""
    rng = np.random.default_rng(seed)
    t = np.arange(samples) / fs
    out = np.empty((files, samples, 4), dtype=np.float32)
    for i in range(files):
        amp = max(0, i - fault_start + 1) / max(1, files - fault_start)
        carrier = np.sin(2*np.pi*4000*t)
        impacts = np.maximum(0, np.sin(2*np.pi*236.4*t))
        x = .3*np.sin(2*np.pi*33.3*t) + rng.normal(0, .2, samples) + amp*.8*impacts*carrier
        out[i] = np.column_stack([x, .9*x, rng.normal(0, .2, samples), rng.normal(0, .2, samples)])
    return out
