"""Rule-based maintenance recommendation demo; not validated for field use."""

STOP_ON_FAILED_STATE = "failed"
STOP_HEALTH_INDEX = 20.0
INSPECT_HEALTH_INDEX = 8.0
INSPECT_TREND_PER_HOUR = 1.0
INSPECT_WITHIN_HOURS = 4


def recommend(component: str, condition: dict, trend_per_hour: float = 0.0) -> dict:
    """Return monitor/inspect/stop with the exact rule and available evidence."""
    state = condition.get("state", "inconclusive")
    health = float(condition.get("health_index") or 0.0)
    if state == STOP_ON_FAILED_STATE or health >= STOP_HEALTH_INDEX:
        action = "stop"
        rule = f"stop when state == {STOP_ON_FAILED_STATE!r} or health_index >= {STOP_HEALTH_INDEX}"
    elif state == "progressive_degradation" or health >= INSPECT_HEALTH_INDEX or trend_per_hour >= INSPECT_TREND_PER_HOUR:
        action = f"inspect within {INSPECT_WITHIN_HOURS} hours"
        rule = (f"inspect when state is progressive_degradation, health_index >= {INSPECT_HEALTH_INDEX}, "
                f"or trend_per_hour >= {INSPECT_TREND_PER_HOUR}")
    else:
        action = "monitor"
        rule = "monitor when stop and inspect conditions are both false"
    return {"component": component, "recommendation": action, "rule": rule,
            "evidence": {"state": state, "health_index": health, "trend_per_hour": float(trend_per_hour)},
            "label": "RULE-BASED DEMO", "validated": False}
