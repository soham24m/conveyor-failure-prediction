"""ISO 281 rated bearing life formulas; IMS ZA-2115 is a roller bearing."""
from __future__ import annotations


DEFAULT_ROLLER_EXPONENT = 10 / 3  # IMS ZA-2115 is a double-row roller bearing.
MILLION_REVOLUTIONS = 1_000_000  # L10 formula is expressed in million revolutions.
MINUTES_PER_HOUR = 60  # Convert shaft rpm to revolutions per hour.


def l10_million_revs(C: float, P: float, p: float = DEFAULT_ROLLER_EXPONENT) -> float:
    """Return L10 in million revolutions; default p is for the IMS roller bearing."""
    if C <= 0 or P <= 0 or p <= 0:
        raise ValueError("C, P, and p must be positive")
    return (C / P) ** p


def l10_hours(C: float, P: float, rpm: float, p: float = DEFAULT_ROLLER_EXPONENT) -> float:
    """Return ISO 281 L10 hours; default exponent is for the IMS roller bearing."""
    if rpm <= 0:
        raise ValueError("rpm must be positive")
    return l10_million_revs(C, P, p) * MILLION_REVOLUTIONS / (MINUTES_PER_HOUR * rpm)
