from src.components.decision import recommend


def test_rule_based_decision_uses_named_thresholds_and_explains_rule():
    result = recommend("gearbox", {"state": "progressive_degradation", "health_index": 2.0}, 0.0)
    assert result["recommendation"] == "inspect within 4 hours"
    assert "progressive_degradation" in result["rule"]
    assert result["label"] == "RULE-BASED DEMO" and result["validated"] is False


def test_failed_component_is_stop():
    assert recommend("motor", {"state": "failed"})["recommendation"] == "stop"
