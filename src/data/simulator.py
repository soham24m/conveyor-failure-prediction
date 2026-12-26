"""Small deterministic bearing degradation simulator for pipeline teaching."""
from __future__ import annotations

import numpy as np

try:
    from features.bearing import FAULT_HZ
except ModuleNotFoundError:
    from ..features.bearing import FAULT_HZ

SAMPLE_RATE_HZ = 20_000  # Reuse the project's vibration sampling rate.
RESONANCE_HZ = 4_000.0  # Assumed structural resonance for synthetic bearing impacts.
BASE_NOISE_STD = 0.20  # Assumed healthy accelerometer noise level.
BASE_SHAFT_AMPLITUDE = 0.30  # Assumed healthy shaft harmonic amplitude.
BASE_SECOND_SHAFT_AMPLITUDE = 0.10  # Assumed healthy second shaft harmonic for overload evidence.
DEFECT_AMPLITUDE_SCALE = 0.8  # Assumed fault impulse scale per severity unit.
OUTER_RACE_ORDER = FAULT_HZ["bpfo"] / FAULT_HZ["shaft"]  # Existing geometry ratio at reference speed.
INNER_RACE_ORDER = FAULT_HZ["bpfi"] / FAULT_HZ["shaft"]  # Existing geometry ratio at reference speed.
ROLLER_ORDER = 2 * FAULT_HZ["bsf"] / FAULT_HZ["shaft"]  # Roller signature uses approximately 2x BSF.
INNER_LOAD_MOD_DEPTH = 0.65  # Assumed rotating load-zone modulation depth.
ROLLER_CAGE_MOD_DEPTH = 0.65  # Assumed rolling-element cage modulation depth.
IMPACT_DECAY_S = 0.12  # Assumed decay time for one synthetic shock.
TRANSIENT_NOISE_GAIN = 2.0  # Assumed temporary friction-noise gain per severity unit.


def simulate_bearing_window(kind: str, rpm: float = 2000.0, severity: float = 1.0,
                            samples: int = 20_000, seed: int = 2026,
                            progressive: bool = False) -> tuple[np.ndarray, dict]:
    """Return one SIMULATED bearing window and exact injected ground truth."""
    valid_kinds = {"healthy", "outer_race", "inner_race", "roller", "impact",
                   "lubrication_loss", "overload"}
    if kind not in valid_kinds or rpm <= 0 or severity < 0:
        raise ValueError("Unsupported kind or invalid rpm/severity")
    rng = np.random.default_rng(seed)
    t = np.arange(samples) / SAMPLE_RATE_HZ
    shaft_hz = rpm / 60.0
    x = BASE_SHAFT_AMPLITUDE * np.sin(2 * np.pi * shaft_hz * t)
    x += BASE_SECOND_SHAFT_AMPLITUDE * np.sin(2 * np.pi * 2 * shaft_hz * t)
    x += rng.normal(0, BASE_NOISE_STD, samples)
    carrier = np.sin(2 * np.pi * RESONANCE_HZ * t)
    bpfo = (FAULT_HZ["bpfo"] / FAULT_HZ["shaft"]) * shaft_hz
    bpfi = (FAULT_HZ["bpfi"] / FAULT_HZ["shaft"]) * shaft_hz
    bsf = (FAULT_HZ["bsf"] / FAULT_HZ["shaft"]) * shaft_hz
    ftf = (FAULT_HZ["ftf"] / FAULT_HZ["shaft"]) * shaft_hz
    active = kind != "healthy"
    end_s = samples / SAMPLE_RATE_HZ if active else 0.0
    if kind == "outer_race":
        envelope = np.maximum(0, np.sin(2 * np.pi * bpfo * t))
        x += severity * DEFECT_AMPLITUDE_SCALE * envelope * carrier
    elif kind == "inner_race":
        load_zone = 1 + INNER_LOAD_MOD_DEPTH * np.cos(2 * np.pi * shaft_hz * t)
        envelope = np.maximum(0, np.sin(2 * np.pi * bpfi * t)) * load_zone
        x += severity * DEFECT_AMPLITUDE_SCALE * envelope * carrier
    elif kind == "roller":
        cage_zone = 1 + ROLLER_CAGE_MOD_DEPTH * np.cos(2 * np.pi * ftf * t)
        envelope = np.maximum(0, np.sin(2 * np.pi * 2 * bsf * t)) * cage_zone
        x += severity * DEFECT_AMPLITUDE_SCALE * envelope * carrier
    elif kind == "impact":
        decay = np.exp(-t / IMPACT_DECAY_S)
        pulse = np.maximum(0, np.sin(2 * np.pi * 12.0 * t))
        x += severity * DEFECT_AMPLITUDE_SCALE * 3 * decay * pulse * carrier
    elif kind == "lubrication_loss":
        x += rng.normal(0, BASE_NOISE_STD * TRANSIENT_NOISE_GAIN * severity, samples)
        x += severity * 0.4 * np.sin(2 * np.pi * 5_000.0 * t)
    elif kind == "overload":
        x *= 1 + severity
    if progressive and kind in {"outer_race", "inner_race", "roller"}:
        # Progressive severity grows through the window for a SIMULATED wear case.
        x += severity * (t / max(t[-1], 1 / SAMPLE_RATE_HZ)) * DEFECT_AMPLITUDE_SCALE * np.maximum(
            0, np.sin(2 * np.pi * bpfo * t)) * carrier
    truth = {"label": "SIMULATED", "kind": kind, "start_s": 0.0 if active else None,
             "end_s": end_s, "severity": severity, "rpm": rpm, "progressive": progressive,
             "bpfo_hz": bpfo, "bpfi_hz": bpfi, "bsf_hz": bsf, "ftf_hz": ftf}
    return x.astype(np.float32), truth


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
