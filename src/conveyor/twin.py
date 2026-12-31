"""ConveyorTwin estimates conveyor health from features, never fault truth.

Input is a timestamped feature dictionary from ConveyorSimulator or an edge
extractor. Output is state, CUSUM, health index, candidate cause, and evidence.
Example: ``twin.ingest({'t': 1, 'belt_speed_m_s': 1.1, ...})``.
"""
from __future__ import annotations
import numpy as np
from src.components.base import Component

CONVEYOR_CUSUM_DRIFT = 0.5
CONVEYOR_CUSUM_THRESHOLD = 4.0
CONVEYOR_CLEAR_SCORE = 0.35
CONVEYOR_CLEAR_MESSAGES = 3
CONVEYOR_DATA_GAP_MULTIPLIER = 1.5
SLIP_WARNING_RATIO = 0.03
BELT_SPEED_DEVIATION_WARNING = 0.04
IDLER_RMS_RATIO_WARNING = 1.25
ENVELOPE_ENERGY_RATIO_WARNING = 1.5
BELT_PERIODICITY_WARNING = 0.30
THROUGHPUT_DEVIATION_WARNING = 0.10
IDLER_TEMPERATURE_RATE_WARNING_C_S = 0.10
IDLER_TEMPERATURE_RISE_WARNING_C = 0.05


class ConveyorTwin(Component):
    """Rule-based component twin for belt and idler signals.

    How it decides: normalize slip, speed, idler vibration, envelope energy,
    belt-revolution periodicity, throughput, temperature slope, and current
    against named thresholds. Their positive excess feeds a CUSUM; crossing
    CONVEYOR_CUSUM_THRESHOLD raises a candidate cause. Physics is ASSUMED.
    """
    def __init__(self):
        self.previous_t = None
        self.previous_temp = None
        self.baseline_rms = []
        self.baseline_temperatures = []
        self.cusum = 0.0
        self.elevated_since = None
        self.clear_count = 0
        self.ended = False
        self.latest = {"time": None, "component": "conveyor", "state": "healthy", "health_index": 0.0,
                       "cusum": 0.0, "candidate_cause": None, "evidence": [],
                       "reason": "Waiting for conveyor telemetry.", "label": "SIMULATED"}

    def ingest(self, message: dict) -> dict:
        t = float(message["t"])
        gap = self.previous_t is not None and t - self.previous_t > CONVEYOR_DATA_GAP_MULTIPLIER
        temp = message.get("idler_temperature_c")
        if temp is None or message.get("belt_speed_m_s") is None:
            self.previous_t = t
            self.latest = {**self.latest, "time": t, "state": "data_gap", "reason": "Belt speed or idler temperature is missing."}
            return self.current_condition()
        temp = float(temp)
        if self.previous_temp is None or self.previous_t is None:
            temp_rate = 0.0
        else:
            temp_rate = (temp - self.previous_temp) / max(t - self.previous_t, 1e-9)
        self.previous_t = t; self.previous_temp = temp
        drive = max(float(message.get("drive_speed_rad_s", 1.0)), 1e-9)
        drive_surface_speed = drive * float(message.get("drive_pulley_radius_m", 0.25))
        belt = float(message["belt_speed_m_s"])
        slip = float(message.get("slip_ratio", (drive_surface_speed - belt) / max(drive_surface_speed, 1e-9)))
        speed_deviation = abs(belt - float(message.get("expected_belt_speed_m_s", drive_surface_speed))) / max(drive_surface_speed, 1e-9)
        rms = float(message.get("idler_rms", 0.0))
        if len(self.baseline_rms) < 30 and self.latest["state"] == "healthy":
            self.baseline_rms.append(rms); self.baseline_temperatures.append(temp)
        rms_base = max(float(np.median(self.baseline_rms)) if self.baseline_rms else 0.35, 1e-8)
        temp_base = float(np.median(self.baseline_temperatures)) if self.baseline_temperatures else temp
        temp_rise = max(0.0, temp - temp_base)
        rms_ratio = rms / rms_base
        envelope_ratio = float(message.get("envelope_energy_ratio", 1.0))
        periodicity = float(message.get("belt_revolution_periodicity", 0.0))
        throughput = float(message.get("throughput_kg_s", 0.0))
        expected_throughput = max(float(message.get("expected_throughput_kg_s", 30.0)), 1e-9)
        throughput_deviation = max(0.0, (expected_throughput - throughput) / expected_throughput)
        current_ratio = float(message.get("current_a", 8.0)) / 8.0
        terms = [max(0.0, slip / SLIP_WARNING_RATIO - 1), max(0.0, speed_deviation / BELT_SPEED_DEVIATION_WARNING - 1),
                 max(0.0, rms_ratio / IDLER_RMS_RATIO_WARNING - 1),
                 max(0.0, envelope_ratio / ENVELOPE_ENERGY_RATIO_WARNING - 1),
                 max(0.0, periodicity / BELT_PERIODICITY_WARNING - 1),
                 max(0.0, throughput_deviation / THROUGHPUT_DEVIATION_WARNING - 1),
                 max(0.0, temp_rate / IDLER_TEMPERATURE_RATE_WARNING_C_S - 1),
                 max(0.0, temp_rise / IDLER_TEMPERATURE_RISE_WARNING_C - 1), max(0.0, (current_ratio - 1.05) / 0.1)]
        score = float(sum(terms))
        self.cusum = max(0.0, self.cusum + score - CONVEYOR_CUSUM_DRIFT)
        if self.cusum >= CONVEYOR_CUSUM_THRESHOLD and self.elevated_since is None: self.elevated_since = t
        if self.elevated_since is not None and score < CONVEYOR_CLEAR_SCORE:
            self.clear_count += 1
            if self.clear_count >= CONVEYOR_CLEAR_MESSAGES:
                self.elevated_since = None; self.cusum = 0.0; self.ended = True
        else: self.clear_count = 0
        evidence = []
        if slip > SLIP_WARNING_RATIO: evidence.append(f"belt slip ratio {slip:.3f} exceeds {SLIP_WARNING_RATIO:.2f}")
        if rms_ratio > IDLER_RMS_RATIO_WARNING: evidence.append(f"idler RMS is {rms_ratio:.2f} x baseline")
        if envelope_ratio > ENVELOPE_ENERGY_RATIO_WARNING: evidence.append(f"idler envelope energy is {envelope_ratio:.2f} x baseline")
        if periodicity > BELT_PERIODICITY_WARNING: evidence.append(f"belt-revolution envelope periodicity is {periodicity:.2f}")
        if throughput_deviation > THROUGHPUT_DEVIATION_WARNING: evidence.append(f"throughput is down {throughput_deviation:.0%}")
        if temp_rate > IDLER_TEMPERATURE_RATE_WARNING_C_S: evidence.append(f"idler temperature rises {temp_rate:.2f} °C/s")
        if temp_rise > IDLER_TEMPERATURE_RISE_WARNING_C: evidence.append(f"idler temperature is {temp_rise:.2f} °C above baseline")
        if current_ratio > 1.2: evidence.append(f"motor current is {current_ratio:.2f} x nominal")
        if gap: state, cause, reason = "data_gap", None, "Conveyor telemetry cadence has a gap."
        elif self.elevated_since is None and self.ended:
            state, cause, reason = "recovered", None, "Conveyor evidence returned below the clear threshold."
            self.ended = False
        elif self.elevated_since is None: state, cause, reason = "healthy", None, "Conveyor features remain inside assumed limits."
        else:
            state = "transient_event" if current_ratio > 1.2 and throughput_deviation > .1 and periodicity < .3 else "progressive_degradation"
            if slip > SLIP_WARNING_RATIO: cause = "belt_slip"
            elif temp_rise > IDLER_TEMPERATURE_RISE_WARNING_C or temp_rate > IDLER_TEMPERATURE_RATE_WARNING_C_S: cause = "idler_seizure"
            elif periodicity > BELT_PERIODICITY_WARNING and rms_ratio < IDLER_RMS_RATIO_WARNING: cause = "mistracking"
            elif periodicity > BELT_PERIODICITY_WARNING and envelope_ratio > ENVELOPE_ENERGY_RATIO_WARNING: cause = "belt_damage"
            elif current_ratio > 1.2 and throughput_deviation > .1: cause = "material_jam"
            elif periodicity > BELT_PERIODICITY_WARNING: cause = "mistracking"
            else: cause = "inconclusive"
            reason = f"Conveyor CUSUM crossed {CONVEYOR_CUSUM_THRESHOLD:.1f}; candidate cause is {cause}."
        self.latest = {"time": t, "component": "conveyor", "state": state, "health_index": score,
                       "cusum": self.cusum, "candidate_cause": cause, "evidence": evidence,
                       "slip_ratio": slip, "belt_speed_deviation": speed_deviation,
                       "throughput_kg_s": throughput,
                       "idler_rms_ratio": rms_ratio, "envelope_energy_ratio": envelope_ratio,
                       "belt_revolution_periodicity": periodicity, "throughput_deviation": throughput_deviation,
                       "idler_temperature_rate_c_s": temp_rate, "reason": reason,
                       "idler_temperature_rise_c": temp_rise,
                       "current_ratio": current_ratio,
                       "label": message.get("label", "SIMULATED")}
        return self.current_condition()

    def current_condition(self) -> dict: return dict(self.latest)
