"""Local SIMULATED DAQ producing multi-rate sensor messages."""
from __future__ import annotations
import numpy as np
import yaml
from .schema import SensorMessage

CLOCK_JITTER_S = 0.002  # Assumed timestamp jitter standard deviation.
CLOCK_OFFSET_S = 0.005  # Assumed fixed gateway clock offset.
FRICTION_TAU_S = 120.0  # Assumed first-order temperature response time.
NOMINAL_RPM = 2000.0  # Assumed rig speed.
NOMINAL_LOAD_NM = 100.0  # Assumed rig torque.


def load_catalogue(path="config/sensors.yaml"):
    """Load SIMULATED assumed sensor specifications from YAML."""
    rows = yaml.safe_load(open(path, encoding="utf-8"))["sensors"]
    return {row["sensor_id"]: row for row in rows}


def temperature_channel(seconds, friction_power, initial=25.0):
    """SIMULATED oil/housing temperature as first-order response to friction power."""
    out = np.empty(len(seconds)); value = float(initial)
    dt = 1.0
    for i, power in enumerate(friction_power):
        value += dt / FRICTION_TAU_S * (25.0 + 0.08 * power - value)
        out[i] = value
    return out


def current_channel(rng, n, load, gear_fault=False):
    """SIMULATED motor current follows load plus gear-fault ripple."""
    t = np.arange(n) / 10000
    return (12.0 + 0.04 * load + rng.normal(0, .1, n)
            + (0.8 if gear_fault else 0.1) * np.sin(2*np.pi*40*t))


def speed_channel(rng, n):
    """SIMULATED rpm channel with small measurement noise."""
    return NOMINAL_RPM + rng.normal(0, 1.0, n)


def load_channel(rng, n, overload=False):
    """SIMULATED torque channel with an overload increment."""
    return NOMINAL_LOAD_NM + (40.0 if overload else 0.0) + rng.normal(0, 0.5, n)


class SimulatedDAQ:
    """Generate one local message per sensor per second with optional dropouts."""
    def __init__(self, duration_s=60, dropout_sensors=None, seed=12, fault_times=None):
        self.duration_s = int(duration_s); self.dropout_sensors = dropout_sensors or {}
        self.fault_times = fault_times or {}
        self.temperature_state = {sid: 25.0 for sid, spec in load_catalogue().items() if spec["type"] == "temperature"}
        self.rng = np.random.default_rng(seed); self.catalogue = load_catalogue()

    def stream(self):
        """Emit messages; synthetic signals are explicitly SIMULATED."""
        for second in range(self.duration_s):
            for sid, spec in self.catalogue.items():
                if second in self.dropout_sensors.get(sid, set()):
                    continue
                fs = int(spec["fs"]); n = max(1, fs)
                noise = self.rng.normal(0, .2, n)
                overload = second in self.fault_times.get("overload", set())
                lubrication = second in self.fault_times.get("lubrication_loss", set())
                gear_fault = second in self.fault_times.get("gear_fault", set())
                if spec["type"] == "temperature":
                    friction = 40.0 if overload or lubrication else 0.0
                    value = temperature_channel([second], [friction], self.temperature_state[sid])[0]
                    self.temperature_state[sid] = float(value)
                    x = np.full(n, value) + noise * .01
                elif sid == "tach":
                    x = speed_channel(self.rng, n)
                elif sid == "load":
                    x = load_channel(self.rng, n, overload)
                elif sid == "current":
                    load = NOMINAL_LOAD_NM + (40.0 if overload else 0.0)
                    x = current_channel(self.rng, n, load, gear_fault)
                elif spec["type"] == "accelerometer":
                    t = np.arange(n) / fs
                    x = .3*np.sin(2*np.pi*(NOMINAL_RPM/60)*t) + noise
                else:
                    x = noise
                t0 = second + CLOCK_OFFSET_S + self.rng.normal(0, CLOCK_JITTER_S)
                yield SensorMessage(1, sid, spec["component_id"], float(t0), float(fs),
                                    spec["unit"], np.asarray(x, np.float32), ["SIMULATED"])

    @staticmethod
    def align(messages, window_s=1.0):
        """Group messages by integer one-second capture windows."""
        bins = {}
        for message in messages:
            bins.setdefault(int(message.t_start // window_s), []).append(message)
        return bins

    def quality(self, messages):
        """Summarize completeness, missing windows and clipping per sensor."""
        counts = {sid: 0 for sid in self.catalogue}; clips = {sid: 0 for sid in self.catalogue}
        for m in messages:
            counts[m.sensor_id] += 1
            low, high = self.catalogue[m.sensor_id]["range"]
            clips[m.sensor_id] += int(np.any((m.samples <= low) | (m.samples >= high)))
        return [{"sensor_id": sid, "completeness": counts[sid]/self.duration_s,
                 "gaps": self.duration_s-counts[sid], "clipped_messages": clips[sid],
                 "label": "SIMULATED"} for sid in counts]
