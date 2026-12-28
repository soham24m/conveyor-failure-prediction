"""SIMULATED gear-mesh indicators with documented simplified definitions."""
import numpy as np
from scipy.stats import kurtosis
from .simulator import GEAR_TEETH, SAMPLE_RATE_HZ


def gear_features(samples, rpm):
    """Return GMF, harmonics, shaft sidebands, TSA and indicators.

    FM4 is implemented as kurtosis (Pearson, Fisher=False) of the residual
    between each revolution and the phase-averaged time-synchronous average.
    Sideband level factor is summed RMS amplitude at GMF +/- shaft over GMF
    amplitude. These are documented simplified forms for this simulation.
    """
    x = np.asarray(samples, float); shaft = rpm / 60; gmf = GEAR_TEETH * shaft
    spec = np.abs(np.fft.rfft(x - x.mean())); freq = np.fft.rfftfreq(len(x), 1/SAMPLE_RATE_HZ)
    def amp(center, width=2.0):
        band = np.abs(freq-center) <= width
        return float(np.max(spec[band])) if np.any(band) else 0.0
    mesh = amp(gmf); harmonics = [amp(k*gmf) for k in (2, 3)]
    side = sum(amp(k*gmf+sign*shaft) for k in (1, 2, 3) for sign in (-1, 1))
    # Phase fold onto 128 bins/revolution using the assumed measured speed.
    rev_samples = max(32, int(round(SAMPLE_RATE_HZ / shaft)))
    nrev = len(x) // rev_samples
    cycles = x[:nrev*rev_samples].reshape(nrev, rev_samples)
    phase_grid = np.linspace(0, 1, 128, endpoint=False)
    resampled = np.vstack([np.interp(phase_grid, np.linspace(0, 1, rev_samples, endpoint=False), row) for row in cycles])
    tsa = resampled.mean(axis=0); residual = (resampled-tsa).ravel()
    fm4 = float(kurtosis(residual, fisher=False, bias=False)) if np.std(residual) else 0.0
    return {"gmf": mesh, "harmonics": float(sum(harmonics)), "sideband": float(side),
            "tsa_rms": float(np.sqrt(np.mean(tsa**2))), "fm4": fm4,
            "sideband_level_factor": float(side/max(mesh, 1e-12))}


def estimate_speed(samples, fs=SAMPLE_RATE_HZ):
    """Estimate shaft rpm from strongest low-frequency non-DC vibration peak."""
    x = np.asarray(samples, float); spec = np.abs(np.fft.rfft(x-x.mean())); freq = np.fft.rfftfreq(len(x), 1/fs)
    band = (freq >= 5) & (freq <= 100)
    bins = np.flatnonzero(band); peak = int(bins[np.argmax(spec[band])])
    offset = 0.0
    if 0 < peak < len(spec)-1:
        left, center, right = np.log(np.maximum(spec[peak-1:peak+2], 1e-12))
        denom = left - 2*center + right
        if denom != 0: offset = float(0.5*(left-right)/denom)
    return float((peak + offset) * fs / len(x) * 60)
