"""Machine-level wrapper that reports the worst state among its components."""
from __future__ import annotations
import yaml

try:
    from components.base import Component
except ModuleNotFoundError:
    from .base import Component

STATE_PRIORITY = {"healthy": 0, "recovered": 1, "data_gap": 2,
                  "transient_event": 3, "progressive_degradation": 4, "failed": 5}


class MachineTwin:
    """Hold component twins and summarize their latest conditions."""

    def __init__(self, components: list[Component]):
        self.components = components
        self.latest: dict[str, dict] = {}
        self.onsets: dict[str, float] = {}
        self.dependencies = yaml.safe_load(open("config/machine.yaml", encoding="utf-8"))["dependencies"]

    def ingest(self, messages: dict[str, dict]) -> dict:
        """Ingest messages keyed by component name, updating provided components."""
        for component in self.components:
            key = component.current_condition().get("component")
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
        conditions = [self.latest.get(component.current_condition().get("component"),
                                      component.current_condition()) for component in self.components]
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
        candidate = min(self.onsets, key=self.onsets.get) if self.onsets else None
        chain = []
        if candidate:
            chain = [candidate]
            chain.extend(edge["effect"] for edge in self.dependencies if edge["source"] == candidate)
            chain.append("throughput_loss")
        now = max((item.get("time") for item in conditions if item.get("time") is not None), default=0.0)
        effects = self.propagated_effects(now)
        return {"time": now,
                "state": worst.get("state", "healthy"), "components_not_healthy": affected,
                "reason": worst.get("reason", "No component reports a fault."),
                "throughput": float(min(capacities, default=1.0)),
                "first_failing_candidate": {"component": candidate, "label": "CANDIDATE"} if candidate else None,
                "root_cause_chain": chain, "propagated_effects": effects}

    def propagated_effects(self, time_s: float) -> list[dict]:
        """Return dependency edges whose assumed delay elapsed after source onset."""
        active = {key for key, value in self.latest.items()
                  if value.get("state") not in {"healthy", "recovered"}}
        return [{**edge, "active_at_s": self.onsets[edge["source"]] + edge["delay_s"], "label": "SIMULATED"}
                for edge in self.dependencies if edge["source"] in active and edge["source"] in self.onsets
                and time_s >= self.onsets[edge["source"]] + edge["delay_s"]]
