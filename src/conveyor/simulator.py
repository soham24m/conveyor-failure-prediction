"""SIMULATED conveyor model that emits sensor features and fault truth.

Inputs are machine time and optional fault intervals. Outputs are belt speed,
throughput, motor current, idler vibration summaries, temperature, and truth. Run
``python scripts/run_conveyor_twin.py`` to exercise these signals.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np

DRIVE_PULLEY_RADIUS_M = 0.25
BELT_LENGTH_M = 50.0
NOMINAL_BELT_SPEED_M_S = 1.5
MATERIAL_LOAD_KG_M = 20.0
IDLER_NOMINAL_RMS = 0.35
IDLER_BASE_TEMPERATURE_C = 28.0
CONVEYOR_SAMPLE_RATE_HZ = 20000
CONVEYOR_NOISE_STD = 0.08


@dataclass(frozen=True)
class ConveyorEvent:
    kind: str
    start_s: float
    duration_s: float
    severity: float


class ConveyorSimulator:
    """Produce one SIMULATED belt sensor frame per machine second."""
    def __init__(self, events: list[ConveyorEvent] | None = None, seed: int = 2026):
        self.events = events or []
        self.rng = np.random.default_rng(seed)

    def stream(self, duration_s: int, *, include_waveform: bool = True):
        for t in range(duration_s):
            active = [event for event in self.events if event.start_s <= t < event.start_s + event.duration_s]
            kind = active[0].kind if active else "healthy"
            severity = active[0].severity if active else 0.0
            speed = NOMINAL_BELT_SPEED_M_S
            current = 8.0
            temperature = IDLER_BASE_TEMPERATURE_C
            slip = 0.0
            periodicity = 0.05
            rms = IDLER_NOMINAL_RMS + self.rng.normal(0, 0.008)
            envelope = 1.0 + self.rng.normal(0, 0.03)
            if kind == "belt_slip":
                slip = 0.02 + 0.22 * severity
                speed *= 1 - slip; current *= 1 + .06 * severity
            elif kind == "belt_damage":
                periodicity = 0.40 + .65 * severity; envelope *= 1 + 4.0 * severity; rms *= 1 + 2 * severity
            elif kind == "idler_seizure":
                temperature += 0.08 + .24 * severity; periodicity = .2 + .55 * severity
                envelope *= 1 + 2.5 * severity; rms *= 1 + 3 * severity; current *= 1 + .2 * severity
            elif kind == "material_jam":
                speed *= 1 - .60 * severity; current *= 1 + 1.2 * severity
            elif kind == "mistracking":
                periodicity = .40 + .65 * severity; current *= 1 + .15 * severity
                temperature += .03 * severity; envelope *= 1 + severity
            throughput = speed * MATERIAL_LOAD_KG_M
            drive_speed = NOMINAL_BELT_SPEED_M_S / DRIVE_PULLEY_RADIUS_M
            frame = {"t": float(t), "label": "SIMULATED", "drive_speed_rad_s": drive_speed,
                   "belt_speed_m_s": speed, "tail_speed_m_s": speed, "slip_ratio": slip,
                   "current_a": current, "idler_rms": float(rms), "envelope_energy_ratio": float(envelope),
                   "belt_revolution_periodicity": float(periodicity), "throughput_kg_s": throughput,
                   "idler_temperature_c": temperature, "fault_truth": kind, "severity": severity,
                   "load_kg_m": MATERIAL_LOAD_KG_M}
            if include_waveform:
                time_s = np.arange(CONVEYOR_SAMPLE_RATE_HZ, dtype=np.float32) / CONVEYOR_SAMPLE_RATE_HZ + t
                phase = np.mod(time_s * speed / BELT_LENGTH_M, 1.0)
                impulses = np.exp(-phase * 60.0) * (phase < 0.05)
                carrier = np.sin(2 * np.pi * 400.0 * time_s)
                frame["idler_waveform"] = (self.rng.normal(0, CONVEYOR_NOISE_STD, CONVEYOR_SAMPLE_RATE_HZ)
                                            + (0.25 + severity) * impulses * carrier).astype(np.float32)
                frame["idler_sample_rate_hz"] = CONVEYOR_SAMPLE_RATE_HZ
            yield frame
