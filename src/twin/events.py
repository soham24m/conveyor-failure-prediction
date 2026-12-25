"""Assumed transient and progressive fault events for the signal-level twin."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

@dataclass(frozen=True)
class Event:
    """Fault event in machine-time seconds; severity is a dimensionless assumption."""
    kind: str
    start_s: float
    duration_s: float
    severity: float

    @property
    def end_s(self) -> float:
        return self.start_s + self.duration_s


SUPPORTED_EVENTS = ("impact", "lubrication_loss", "overload", "intermittent_race_fault")
INTERMITTENT_CYCLES = 4  # Assumed number of on/off bursts inside one intermittent event.
RESONANCE_HZ = 4000.0  # Assumed structural resonance used in the signal-level simulator.
LUBRICATION_NOISE_GAIN = 1.5  # Assumed temporary broadband noise multiplier per severity unit.
LUBRICATION_HIGH_BAND_GAIN = 0.25  # Assumed mild extra high-frequency carrier amplitude.
IMPACT_RATE_HZ = 12.0  # Assumed debris impact repetition rate during one impact event.


def event_mask(event: Event, time_s: np.ndarray) -> np.ndarray:
    """Return samples in an event window, including the start and excluding the end."""
    time = np.asarray(time_s, dtype=float)
    active = (time >= event.start_s) & (time < event.end_s)
    if event.kind == "intermittent_race_fault" and event.duration_s > 0:
        phase = (time - event.start_s) / event.duration_s
        active &= (np.floor(phase * INTERMITTENT_CYCLES).astype(int) % 2) == 0
    return active


def apply_events(signal: np.ndarray, time_s: np.ndarray, events: list[Event], *,
                 fs: float, rpm: float, load: float, rng: np.random.Generator) -> np.ndarray:
    """Apply transient events to a one-dimensional healthy vibration signal."""
    x = np.asarray(signal, dtype=float).copy()
    time = np.asarray(time_s, dtype=float)
    if x.shape != time.shape:
        raise ValueError("signal and time_s must have equal shapes")
    for event in events:
        if event.kind not in SUPPORTED_EVENTS:
            raise ValueError(f"Unsupported event kind: {event.kind}")
        mask = event_mask(event, time)
        local = time[mask] - event.start_s
        if not np.any(mask):
            continue
        if event.kind == "impact":
            decay = np.exp(-local / max(event.duration_s / 3, 1 / fs))
            impulse_phase = np.sin(2 * np.pi * IMPACT_RATE_HZ * local)
            carrier = np.sin(2 * np.pi * RESONANCE_HZ * time[mask])
            x[mask] += event.severity * 2.0 * decay * np.maximum(impulse_phase, 0) * carrier
        elif event.kind == "lubrication_loss":
            broadband = rng.normal(0, 0.25 * LUBRICATION_NOISE_GAIN * event.severity, mask.sum())
            high = (LUBRICATION_HIGH_BAND_GAIN * event.severity
                    * np.sin(2 * np.pi * RESONANCE_HZ * time[mask]))
            x[mask] += broadband + high
        elif event.kind == "overload":
            x[mask] *= 1 + event.severity
        elif event.kind == "intermittent_race_fault":
            bpfo = 3.58 * rpm / 60.0  # Assumed outer-race order; scales with current shaft rpm.
            impulse = np.maximum(0, np.sin(2 * np.pi * bpfo * time[mask]))
            x[mask] += event.severity * impulse * np.sin(2 * np.pi * RESONANCE_HZ * time[mask])
    return x
