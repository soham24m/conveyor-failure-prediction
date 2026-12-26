"""Small rule-based bearing fault diagnosis with human-readable evidence."""
from __future__ import annotations

try:
    from rca.signatures import relative_signatures
except ModuleNotFoundError:
    from .signatures import relative_signatures

LINE_RATIO_THRESHOLD = 2.0  # A defect line family must exceed twice its baseline score.
IMPACT_KURTOSIS_RATIO = 1.5  # Impact candidate requires a clear impulsiveness increase.
IMPACT_CREST_RATIO = 1.4  # Impact candidate also needs a higher peak-to-RMS value.
FRICTION_RATIO_THRESHOLD = 1.5  # Lubrication loss candidate needs a raised high/low band ratio.
SHAFT_GAIN_THRESHOLD = 1.5  # Overload candidate needs raised once/twice shaft amplitudes.
CAUSE_SCORE_THRESHOLD = 0.55  # A candidate must reach this normalized rule score.
INCONCLUSIVE_MARGIN = 0.12  # Close top scores are ambiguous and reported inconclusive.
HEALTHY_SCORE = 0.6  # Healthy passes the shared 0.55 score threshold when evidence stays near baseline.
HEALTHY_RATIO_LIMIT = 1.5  # Scores below this ratio are treated as ordinary baseline variation.


def diagnose(window, rpm: float, healthy_reference: dict[str, float],
             twin_state: str | None = None) -> dict:
    """Rank likely causes and attach transient/wear wording from an optional twin state."""
    ratio = relative_signatures(window, rpm, healthy_reference)
    # Race and roller causes use defect-frequency line families with harmonics.
    line_scores = {"outer_race": max(ratio["bpfo"] - 1, 0),
                   "inner_race": max(ratio["bpfi"] - 1, 0),
                   "roller": max(ratio["bsf"] - 1, 0)}
    # Impact uses impulsiveness without a matching sustained bearing-frequency line.
    defect_peak = max(ratio["bpfo"], ratio["bpfi"], ratio["bsf"])
    impact_evidence = min(max(ratio["kurtosis"] - 1, 0) / IMPACT_KURTOSIS_RATIO,
                          max(ratio["crest_factor"] - 1, 0) / IMPACT_CREST_RATIO)
    impact_score = impact_evidence if defect_peak < LINE_RATIO_THRESHOLD else impact_evidence * 0.35
    # Lubrication loss raises the high/low energy ratio without a large impulse signature.
    impulsive = max(ratio["kurtosis"], ratio["crest_factor"])
    lubrication_score = min(max(ratio["high_low_energy"] - 1, 0) / FRICTION_RATIO_THRESHOLD, 1)
    if impulsive > IMPACT_KURTOSIS_RATIO:
        lubrication_score *= 0.5
    # Overload raises shaft harmonics while defect lines and impulsiveness stay modest.
    shaft_gain = min(max(ratio["shaft_1x"] - 1, 0), max(ratio["shaft_2x"] - 1, 0)) / SHAFT_GAIN_THRESHOLD
    no_fault_line = defect_peak < LINE_RATIO_THRESHOLD
    overload_score = shaft_gain if no_fault_line and impulsive < IMPACT_KURTOSIS_RATIO else shaft_gain * 0.4
    healthy = max(ratio.values()) < HEALTHY_RATIO_LIMIT
    scores = {"healthy": HEALTHY_SCORE if healthy else 0.0,
              **line_scores, "impact": impact_score, "lubrication_loss": lubrication_score,
              "overload": overload_score}
    evidence_text = {
        "outer_race": f"BPFO family is {ratio['bpfo']:.2f} times baseline across 1x–3x harmonics",
        "inner_race": f"BPFI family is {ratio['bpfi']:.2f} times baseline across 1x–3x harmonics",
        "roller": f"2xBSF family is {ratio['bsf']:.2f} times baseline across 1x–3x harmonics",
        "impact": f"kurtosis ratio {ratio['kurtosis']:.2f}, crest ratio {ratio['crest_factor']:.2f}, strongest defect-line ratio {defect_peak:.2f}",
        "lubrication_loss": f"3–10 kHz / 0–3 kHz energy ratio is {ratio['high_low_energy']:.2f} times baseline; impulsiveness ratio {impulsive:.2f}",
        "overload": f"shaft 1x ratio {ratio['shaft_1x']:.2f}, 2x ratio {ratio['shaft_2x']:.2f}; strongest defect-line ratio {defect_peak:.2f}",
        "healthy": "all rule evidence remains near the healthy reference",
    }
    ranked = sorted(scores, key=scores.get, reverse=True)
    candidates = [{"cause": cause, "score": float(scores[cause]), "evidence": evidence_text[cause]}
                  for cause in ranked]
    top, second = candidates[0], candidates[1]
    if healthy:
        likely = "healthy"
    elif top["score"] < CAUSE_SCORE_THRESHOLD or top["score"] - second["score"] <= INCONCLUSIVE_MARGIN:
        likely = "inconclusive"
    else:
        likely = top["cause"]
    time_class = "wear" if twin_state == "progressive_degradation" else "transient" if twin_state == "transient_event" else None
    if likely not in {"inconclusive", "healthy"} and time_class:
        display = f"{likely.replace('_', ' ')} {time_class}"
    else:
        display = likely
    return {"likely_cause": likely, "display": display, "time_class": time_class,
            "ranked": candidates, "relative_evidence": ratio}
