"""Common contract for bearing, gearbox, and future machine components."""
from __future__ import annotations

from abc import ABC, abstractmethod


class Component(ABC):
    """Component that consumes one message and reports its current condition."""

    @abstractmethod
    def ingest(self, message: dict) -> dict:
        """Consume a timestamped component message."""

    @abstractmethod
    def current_condition(self) -> dict:
        """Return time, component, state, health_index, and reason."""
