"""Machine-level wrapper that reports the worst state among its components."""
from __future__ import annotations
import yaml

try:
    from components.base import Component
except ModuleNotFoundError:
    from .base import Component

STATE_PRIORITY = {"healthy": 0, "recovered": 1, "data_gap": 2,
                  "transient_event": 3, "progressive_degradation": 4, "failed": 5}
ROOT_CAUSE_TIE_WINDOW_S = 5.0
HEALTH_TO_CAPACITY_SCALE = 0.01


class MachineTwin:
    """Hold component twins and summarize their latest conditions.

    How it decides: pick the highest-priority reported state, estimate capacity
    from component health, and name a first-failing CANDIDATE only when onset
    times are separated by more than ROOT_CAUSE_TIE_WINDOW_S and no data gap
    exists. Coupling effects use the configured ASSUMED gains and delays.
    """

    def __init__(self, components: list[Component]):
        self.components = components
        self.latest: dict[str, dict] = {}
        self.onsets: dict[str, float] = {}
        cfg = yaml.safe_load(open("config/machine.yaml", encoding="utf-8"))
        self.dependencies = cfg["dependencies"]
        self.nominal_throughput_kg_s = float(cfg.get("nominal_throughput_kg_s", 30.0))

    def ingest(self, messages: dict[str, dict]) -> dict:
        """Ingest messages keyed by component name, updating provided components."""
        for component in self.components:
            key = component.current_condition().get("component")
            if key == "bearing":
                key = "driven_bearing"
            if key in messages:
                self.latest[key] = component.ingest(messages[key])
                if self.latest[key].get("state") not in {"healthy", "recovered"}:
                    self.onsets.setdefault(key, float(self.latest[key].get("time", 0.0)))
                else:
                    self.onsets.pop(key, None)
        return self.machine_condition()

    def machine_condition(self) -> dict:
        """Return worst state and a list of components that are not healthy.

        Coupling and capacity rules are SIMULATED assumptions from config/machine.yaml.
        """
        conditions = []
        for component in self.components:
            key = component.current_condition().get("component")
            if key == "bearing": key = "driven_bearing"
            condition = self.latest.get(key, component.current_condition())
            conditions.append({**condition, "component": key})
        if not conditions:
            return {"time": None, "state": "healthy", "components_not_healthy": [], "reason": "No components configured.", "throughput": 1.0, "first_failing_candidate": None, "root_cause_chain": []}
        worst = max(conditions, key=lambda item: STATE_PRIORITY.get(item.get("state", "healthy"), 0))
        affected = [{"component": item.get("component"), "state": item.get("state"),
                     "health_index": item.get("health_index"), "reason": item.get("reason")}
                    for item in conditions if item.get("state") != "healthy"]
        capacities = []
        for item in conditions:
            state = item.get("state", "healthy"); health = item.get("health_index") or 0.0
            factor = (0.0 if state == "failed" else 1.0 if state in {"healthy", "recovered"} else
                      (0.8 if state == "transient_event" else max(0.2, 1.0-min(abs(float(health))*0.01, 0.8))))
            capacities.append(factor)
        now = max((item.get("time") for item in conditions if item.get("time") is not None), default=0.0)
        effects = self.propagated_effects(now)
        active = [key for key, item in self.latest.items()
                  if item.get("state") not in {"healthy", "recovered"}]
        uncertain = any(item.get("state") == "data_gap" for item in conditions)
        ordered_onsets = sorted((self.onsets[key], key) for key in active if key in self.onsets)
        tied = len(ordered_onsets) > 1 and ordered_onsets[1][0] - ordered_onsets[0][0] <= ROOT_CAUSE_TIE_WINDOW_S
        candidate = ordered_onsets[0][1] if ordered_onsets and not tied and not uncertain else None
        throughput_factor = min(capacities, default=1.0)
        conveyor = self.latest.get("conveyor")
        nominal = self.nominal_throughput_kg_s
        belt_rate = float(conveyor.get("throughput_kg_s", nominal)) if conveyor else nominal
        throughput = max(0.0, min(1.0, belt_rate / max(nominal, 1e-9))) * throughput_factor
        state = "inconclusive" if tied or uncertain else worst.get("state", "healthy")
        reason = ("Evidence is weak because component onsets overlap." if tied else
                  "Evidence is incomplete because a component has a data gap." if uncertain else
                  worst.get("reason", "No component reports a fault."))
        chain = self._candidate_chain(candidate, effects) if candidate else []
        if chain and throughput < 1.0 and chain[-1] != "throughput loss":
            chain.append("throughput loss")
        return {"time": now,
                "state": state, "components_not_healthy": affected,
                "reason": reason,
                "throughput": float(throughput),
                "first_failing_candidate": {"component": candidate, "label": "CANDIDATE"} if candidate else None,
                "root_cause_chain": chain, "root_cause_label": "CANDIDATE" if chain else "inconclusive",
                "propagated_effects": effects}

    @staticmethod
    def _candidate_chain(candidate, effects):
        source_phrase = {"motor": "motor overload or overheating", "gearbox": "gear fault",
                         "driven_bearing": "bearing fault", "conveyor": "conveyor fault"}.get(candidate, candidate)
        chain = [source_phrase]
        active = [item["effect"] for item in effects if item["source"] == candidate]
        if "gearbox_load_increase" in active: chain.append("gearbox load increase")
        if "current_ripple" in active: chain.append("motor current ripple rise")
        if "vibration_leakage" in active: chain.append("neighbouring vibration rise")
        if "belt_speed_drop" in active: chain.append("belt speed drop")
        if "motor_current_temperature_rise" in active: chain.append("motor current and temperature rise")
        return chain

    def propagated_effects(self, time_s: float) -> list[dict]:
        """Return dependency edges whose assumed delay elapsed after source onset."""
        active = {key for key, value in self.latest.items()
                  if value.get("state") not in {"healthy", "recovered"}}
        return [{**edge, "active_at_s": self.onsets[edge["source"]] + edge["delay_s"],
                 "intensity": min(1.0, abs(float(self.latest[edge["source"]].get("health_index") or 0.0))
                                  * HEALTH_TO_CAPACITY_SCALE * edge["gain"]), "label": "SIMULATED"}
                for edge in self.dependencies if edge["source"] in active and edge["source"] in self.onsets
                and time_s >= self.onsets[edge["source"]] + edge["delay_s"]]
