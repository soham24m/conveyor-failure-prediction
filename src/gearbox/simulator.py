"""Signal-level SIMULATED single gear pair and gateway-like stream."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SAMPLE_RATE_HZ = 20_000  # Reuse the project's simulated accelerometer sample rate.
SAMPLES_PER_MESSAGE = 20_480  # Match the bearing gateway payload size.
MESSAGE_PERIOD_S = 1.0  # Assumed gateway cadence for component messages.
GEAR_TEETH = 24  # Assumed tooth count because the real gearbox geometry is unavailable.
BASE_RPM = 2000.0  # Assumed shaft speed for the demo gear pair.
BASE_LOAD = 1.0  # Normalized assumed gearbox load.
NOISE_STD = 0.20  # Assumed sensor noise level.
GMF_AMPLITUDE = 0.25  # Assumed healthy gear mesh vibration amplitude.
SHAFT_HARMONIC_AMPLITUDE = 0.08  # Assumed observable once-per-revolution vibration for speed estimation.
GMF_HARMONIC_TWO = 0.08  # Assumed healthy second mesh harmonic amplitude.
GMF_HARMONIC_THREE = 0.03  # Assumed healthy third mesh harmonic amplitude.
CHIP_IMPULSE_AMPLITUDE = 0.8  # Assumed once-per-revolution chip impulse amplitude.
CHIP_SIDEband_GAIN = 0.55  # Assumed mesh sideband modulation for a chipped tooth.
WEAR_GROWTH_TIME_S = 300.0  # Assumed progressive wear growth time scale.


@dataclass(frozen=True)
class GearEvent:
    """SIMULATED gear event with start/end time and assumed severity."""
    kind: str
    start_s: float
    duration_s: float
    severity: float

    @property
    def end_s(self) -> float:
        return self.start_s + self.duration_s


class GearSimulator:
    """Generate one gear-pair vibration message per simulated second."""

    def __init__(self, duration_s: int, *, events: list[GearEvent] | None = None,
                 wear_start_s: float | None = None, seed: int = 2026):
        self.duration_s = duration_s
        self.events = events or []
        self.wear_start_s = wear_start_s
        self.rng = np.random.default_rng(seed)

    def ground_truth_events(self) -> list[dict]:
        """Return event table rows for this SIMULATED gear run."""
        rows = [{"kind": e.kind, "start_s": e.start_s, "end_s": e.end_s,
                 "severity": e.severity, "label": "SIMULATED"} for e in self.events]
        if self.wear_start_s is not None:
            rows.append({"kind": "wear", "start_s": self.wear_start_s,
                         "end_s": float(self.duration_s), "severity": 1.0, "label": "SIMULATED"})
        return rows

    def stream(self):
        """Yield timestamped gear messages in the same shape as the bearing stream."""
        for second in range(self.duration_s):
            t0 = float(second)
            rpm = BASE_RPM
            shaft = rpm / 60.0
            gmf = GEAR_TEETH * shaft
            t = t0 + np.arange(SAMPLES_PER_MESSAGE) / SAMPLE_RATE_HZ
            amplitude = GMF_AMPLITUDE
            sideband = 0.0
            impulse = 0.0
            for event in self.events:
                if event.start_s <= t0 < event.end_s:
                    if event.kind == "transient_overload":
                        amplitude *= 1 + event.severity
                    elif event.kind == "tooth_crack_or_chip":
                        sideband = CHIP_SIDEband_GAIN * event.severity
                        impulse = CHIP_IMPULSE_AMPLITUDE * event.severity
            if self.wear_start_s is not None and t0 >= self.wear_start_s:
                growth = np.expm1((t0 - self.wear_start_s) / WEAR_GROWTH_TIME_S)
                amplitude += GMF_AMPLITUDE * growth
                sideband += growth
            mesh = (amplitude * np.sin(2 * np.pi * gmf * t)
                    + GMF_HARMONIC_TWO * np.sin(2 * np.pi * 2 * gmf * t)
                    + GMF_HARMONIC_THREE * np.sin(2 * np.pi * 3 * gmf * t))
            if sideband:
                mesh *= 1 + sideband * np.cos(2 * np.pi * shaft * t)
            shaft_component = SHAFT_HARMONIC_AMPLITUDE * np.sin(2 * np.pi * shaft * t)
            x = mesh + shaft_component + self.rng.normal(0, NOISE_STD, SAMPLES_PER_MESSAGE)
            if impulse:
                phase = np.mod(t * shaft, 1.0)
                x += impulse * np.exp(-phase * 40) * (phase < 0.08)
            yield {"t": t0, "rpm": rpm, "load": BASE_LOAD, "samples": x.astype(np.float32)}
