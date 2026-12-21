"""The requested 11 per-snapshot bearing condition features."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, hilbert, sosfiltfilt
from scipy.stats import kurtosis, skew

FEATURE_NAMES = ["rms", "peak", "kurtosis", "skewness", "crest_factor",
                 "log_rms_0_1khz", "log_rms_1_3khz", "log_rms_3_6khz", "log_rms_6_10khz",
                 "bpfo_peak_snr", "bpfi_peak_snr"]
FAULT_HZ = {"shaft": 33.3, "bpfo": 236.4, "bpfi": 296.9, "bsf": 139.9, "ftf": 14.8}


def extract_features(x: np.ndarray, fs: float = 20_000) -> np.ndarray:
    x = np.asarray(x, dtype=float).reshape(-1)
    if not np.isfinite(x).all() or len(x) < 32:
        raise ValueError("Signal must contain at least 32 finite samples")
    rms = np.sqrt(np.mean(x*x)); peak = np.max(np.abs(x))
    spectrum = np.abs(np.fft.rfft(x - x.mean()))
    freq = np.fft.rfftfreq(len(x), 1/fs)
    bands = [(0, 1000), (1000, 3000), (3000, 6000), (6000, min(10000, fs/2))]
    band_logs = [np.log10(np.sqrt(np.mean(spectrum[(freq >= lo) & (freq < hi)]**2)) + 1e-12) for lo, hi in bands]
    lo, hi = 2000, min(8000, fs*.48)
    sos = butter(4, [lo, hi], btype="bandpass", fs=fs, output="sos")
    envelope = np.abs(hilbert(sosfiltfilt(sos, x)))
    env_spec = np.abs(np.fft.rfft(envelope-envelope.mean()))
    env_freq = np.fft.rfftfreq(len(x), 1/fs)
    snrs = []
    for fundamental in (FAULT_HZ["bpfo"], FAULT_HZ["bpfi"]):
        region = (env_freq >= fundamental) & (env_freq <= 3*fundamental)
        local = env_spec[region]
        snrs.append(float(local.max() / max(np.median(local), 1e-12)))
    return np.asarray([rms, peak, kurtosis(x, fisher=False, bias=False), skew(x, bias=False),
                       peak/max(rms, 1e-12), *band_logs, *snrs], dtype=float)


def feature_matrix(signals: np.ndarray, fs: float = 20_000) -> np.ndarray:
    return np.vstack([extract_features(row, fs) for row in signals])
