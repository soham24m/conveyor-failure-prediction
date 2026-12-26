"""Envelope, impulsiveness, friction, and shaft signatures for bearing RCA."""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, hilbert, sosfiltfilt
from scipy.stats import kurtosis

try:
    from features.bearing import FAULT_HZ
except ModuleNotFoundError:
    from ..features.bearing import FAULT_HZ

SAMPLE_RATE_HZ = 20_000  # Project sampling rate for the IMS and teaching signals.
RESONANCE_LOW_HZ = 2_000.0  # Assumed lower edge of the bearing resonance band.
RESONANCE_HIGH_HZ = 8_000.0  # Assumed upper edge of the bearing resonance band.
SLIP_TOLERANCE = 0.03  # Allow three percent frequency slip around each expected line.
LOCAL_MEDIAN_HALF_WIDTH_HZ = 40.0  # Sideband region used to estimate the local envelope floor.
LOCAL_EXCLUSION_HZ = 5.0  # Exclude the target line when computing its local median.
ENERGY_EPSILON = 1e-12  # Keep ratios finite for a zero-energy frequency band.
REFERENCE_FLOOR = 1e-9  # Keep evidence ratios finite when a healthy signature is near zero.
HIGH_BAND_LOW_HZ = 3_000.0  # High band used as a broadband friction indicator.
HIGH_BAND_HIGH_HZ = 10_000.0  # Upper high-band edge at Nyquist for 20 kHz sampling.
LOW_BAND_LOW_HZ = 0.0  # Low reference band starts at DC.
LOW_BAND_HIGH_HZ = 3_000.0  # Low reference band ends where the friction band starts.
HARMONICS = (1, 2, 3)  # Inspect the first three harmonics of each defect frequency.
SHAFT_HARMONICS = (1, 2)  # Track once- and twice-per-revolution amplitudes.


def defect_frequencies(rpm: float) -> dict[str, float]:
    """Scale existing bearing geometry frequencies to the current shaft speed."""
    ratio = (rpm / 60.0) / FAULT_HZ["shaft"]
    return {name: value * ratio for name, value in FAULT_HZ.items()}


def _line_snr(freq: np.ndarray, spectrum: np.ndarray, target: float) -> float:
    """Peak within slip tolerance divided by the local median spectral floor."""
    band = abs(target) * SLIP_TOLERANCE
    band = max(band, 1.0 / max(freq[-1] * 2, 1.0))
    local = (freq >= target - LOCAL_MEDIAN_HALF_WIDTH_HZ) & (freq <= target + LOCAL_MEDIAN_HALF_WIDTH_HZ)
    line = (freq >= target - band) & (freq <= target + band)
    floor_mask = local & ~((freq >= target - LOCAL_EXCLUSION_HZ) & (freq <= target + LOCAL_EXCLUSION_HZ))
    if not line.any() or not floor_mask.any():
        return 0.0
    floor = max(float(np.median(spectrum[floor_mask])), ENERGY_EPSILON)
    return float(np.max(spectrum[line]) / floor)


def envelope_spectrum(window: np.ndarray, fs: float = SAMPLE_RATE_HZ) -> tuple[np.ndarray, np.ndarray]:
    """Return frequency and magnitude of the shared resonance-band envelope spectrum."""
    x = np.asarray(window, dtype=float).reshape(-1)
    sos = butter(4, [RESONANCE_LOW_HZ, min(RESONANCE_HIGH_HZ, fs * 0.48)],
                 btype="bandpass", fs=fs, output="sos")
    envelope = np.abs(hilbert(sosfiltfilt(sos, x)))
    spectrum = np.abs(np.fft.rfft(envelope - envelope.mean()))
    freq = np.fft.rfftfreq(len(envelope), 1 / fs)
    return freq, spectrum


def signatures(window: np.ndarray, rpm: float, fs: float = SAMPLE_RATE_HZ) -> dict[str, float]:
    """Compute raw evidence signatures from one vibration window and shaft rpm."""
    x = np.asarray(window, dtype=float).reshape(-1)
    if len(x) < 1024 or not np.isfinite(x).all() or rpm <= 0:
        raise ValueError("window must contain at least 1024 finite samples and rpm must be positive")
    env_freq, env_spectrum = envelope_spectrum(x, fs)
    geometry = defect_frequencies(rpm)
    result: dict[str, float] = {}
    for family in ("bpfo", "bpfi", "bsf", "ftf"):
        order = 2 if family == "bsf" else 1
        fundamental = geometry[family] * order
        result[family] = float(sum(_line_snr(env_freq, env_spectrum, fundamental * h) for h in HARMONICS))
    result["kurtosis"] = float(kurtosis(x, fisher=False, bias=False))
    result["crest_factor"] = float(np.max(np.abs(x)) / max(np.sqrt(np.mean(x * x)), ENERGY_EPSILON))
    raw_spectrum = np.abs(np.fft.rfft(x - x.mean())) ** 2
    raw_freq = np.fft.rfftfreq(len(x), 1 / fs)
    high = (raw_freq >= HIGH_BAND_LOW_HZ) & (raw_freq < min(HIGH_BAND_HIGH_HZ, fs / 2))
    low = (raw_freq >= LOW_BAND_LOW_HZ) & (raw_freq < LOW_BAND_HIGH_HZ)
    result["high_low_energy"] = float((raw_spectrum[high].sum() + ENERGY_EPSILON)
                                      / (raw_spectrum[low].sum() + ENERGY_EPSILON))
    shaft = rpm / 60.0
    for harmonic in SHAFT_HARMONICS:
        target = shaft * harmonic
        idx = int(np.argmin(np.abs(raw_freq - target)))
        result[f"shaft_{harmonic}x"] = float(np.sqrt(raw_spectrum[idx]))
    return result


def healthy_reference(windows: list[np.ndarray], rpm: float, fs: float = SAMPLE_RATE_HZ) -> dict[str, float]:
    """Use the median signatures of healthy baseline windows as the reference."""
    if not windows:
        raise ValueError("At least one healthy baseline window is required")
    rows = [signatures(window, rpm, fs) for window in windows]
    return {key: float(np.median([row[key] for row in rows])) for key in rows[0]}


def relative_signatures(window: np.ndarray, rpm: float, reference: dict[str, float],
                        fs: float = SAMPLE_RATE_HZ) -> dict[str, float]:
    """Express all raw signature values as ratios to a healthy baseline."""
    raw = signatures(window, rpm, fs)
    return {key: raw[key] / max(float(reference.get(key, 0.0)), REFERENCE_FLOOR) for key in raw}
