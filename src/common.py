"""Shared vibration feature and alarm helpers."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, hilbert, sosfiltfilt
from scipy.stats import kurtosis, skew


def features(x: np.ndarray, fs: float, fault_hz: float = 236.0) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    rms = float(np.sqrt(np.mean(x * x)))
    peak = float(np.max(np.abs(x)))
    time = [rms, peak, float(kurtosis(x, fisher=False, bias=False)),
            peak / max(rms, np.finfo(float).tiny), float(skew(x, bias=False))]
    # A modest resonance band around the impacts, followed by envelope spectrum.
    lo, hi = max(10.0, fault_hz - 80.0), min(fs * 0.48, fault_hz + 80.0)
    sos = butter(3, [lo, hi], btype="bandpass", fs=fs, output="sos")
    env = np.abs(hilbert(sosfiltfilt(sos, x)))
    spec = np.abs(np.fft.rfft(env - env.mean())) ** 2
    freq = np.fft.rfftfreq(len(env), 1.0 / fs)
    band = (freq >= fault_hz - 5.0) & (freq <= fault_hz + 5.0)
    return np.asarray(time + [float(spec[band].sum())])


def first_consecutive(values: np.ndarray, threshold: float, count: int = 3) -> int | None:
    hit = np.asarray(values) > threshold
    for i in range(count - 1, len(hit)):
        if hit[i-count+1:i+1].all():
            return i - count + 1
    return None
