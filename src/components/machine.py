"""Machine-level wrapper that reports the worst state among its components."""
from __future__ import annotations

try:
    from components.base import Component
except ModuleNotFoundError:
    from .base import Component

STATE_PRIORITY = {"healthy": 0, "recovered": 1, "data_gap": 2,
                  "transient_event": 3, "progressive_degradation": 4}


class MachineTwin:
    """Hold component twins and summarize their latest conditions."""

    def __init__(self, components: list[Component]):
        self.components = components
        self.latest: dict[str, dict] = {}

    def ingest(self, messages: dict[str, dict]) -> dict:
        """Ingest messages keyed by component name, updating provided components."""
        for component in self.components:
            key = component.current_condition().get("component")
            if key in messages:
                self.latest[key] = component.ingest(messages[key])
        return self.machine_condition()

    def machine_condition(self) -> dict:
        """Return worst state and a list of components that are not healthy.

        TODO: add physical coupling and cascade reasoning when those relationships
        are known. This starter combines component states only.
        """
        conditions = [self.latest.get(component.current_condition().get("component"),
                                      component.current_condition()) for component in self.components]
        if not conditions:
            return {"time": None, "state": "healthy", "components_not_healthy": [], "reason": "No components configured."}
        worst = max(conditions, key=lambda item: STATE_PRIORITY.get(item.get("state", "healthy"), 0))
        affected = [{"component": item.get("component"), "state": item.get("state"),
                     "health_index": item.get("health_index"), "reason": item.get("reason")}
                    for item in conditions if item.get("state") != "healthy"]
        return {"time": max((item.get("time") for item in conditions if item.get("time") is not None), default=None),
                "state": worst.get("state", "healthy"), "components_not_healthy": affected,
                "reason": worst.get("reason", "No component reports a fault.")}
