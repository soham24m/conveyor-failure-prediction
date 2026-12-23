"""Physics-motivated and linear HI extrapolation with prospective cutoffs."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import curve_fit

EXP_PARAMETER_EPSILON = 1e-10  # Strictly positive lower bounds for damage growth.
MIN_FIT_POINTS = 3  # Minimum observations for either two-parameter trend model.
EXTRAPOLATION_HORIZON_MULTIPLIER = 2.0  # Search up to twice the observed post-onset duration.


def exponential_damage(t: np.ndarray | float, c: float, a: float, k: float) -> np.ndarray:
    """HI model c + a*exp(k*t), with accelerating growth when a,k are positive."""
    return c + a * np.exp(k * np.asarray(t, dtype=float))


@dataclass
class FitResult:
    model: str
    params: tuple[float, ...] | None
    fit_status: str

    def predict(self, t: np.ndarray | float) -> np.ndarray:
        if self.params is None:
            return np.full_like(np.asarray(t, dtype=float), np.nan)
        if self.model == "linear":
            return self.params[0] + self.params[1] * np.asarray(t, dtype=float)
        return exponential_damage(t, *self.params)


def fit_linear(t: np.ndarray, y: np.ndarray) -> FitResult:
    """Fit the data-driven straight-line baseline."""
    if len(t) < MIN_FIT_POINTS or not np.isfinite(t).all() or not np.isfinite(y).all():
        return FitResult("linear", None, "fit failed: insufficient or non-finite data")
    try:
        slope, intercept = np.polyfit(t, y, 1)
        return FitResult("linear", (float(intercept), float(slope)), "ok")
    except (ValueError, np.linalg.LinAlgError) as exc:
        return FitResult("linear", None, f"fit failed: {exc}")


def fit_exponential(t: np.ndarray, y: np.ndarray) -> FitResult:
    """Fit monotone accelerating damage; positive amplitude and rate are bounded."""
    if len(t) < MIN_FIT_POINTS or not np.isfinite(t).all() or not np.isfinite(y).all():
        return FitResult("exponential", None, "fit failed: insufficient or non-finite data")
    try:
        span = max(float(np.ptp(t)), 1.0)
        amp0 = max(float(y[-1] - y[0]), EXP_PARAMETER_EPSILON * 10)
        p0 = (float(y[0] - amp0), amp0, 1.0 / span)
        params, _ = curve_fit(
            exponential_damage, t, y, p0=p0,
            bounds=([-np.inf, EXP_PARAMETER_EPSILON, EXP_PARAMETER_EPSILON],
                    [np.inf, np.inf, np.inf]), maxfev=20000,
        )
        return FitResult("exponential", tuple(float(v) for v in params), "ok")
    except (RuntimeError, ValueError, FloatingPointError) as exc:
        return FitResult("exponential", None, f"fit failed: {exc}")


def crossing_time(fit: FitResult, level: float, start: float, end: float) -> float | None:
    """Find the first future fitted crossing using a dense deterministic grid."""
    if fit.params is None or end <= start:
        return None
    grid = np.linspace(start, end, 20001)  # Resolution controls numerical crossing precision.
    values = fit.predict(grid) - level
    hits = np.flatnonzero(values >= 0)
    if not len(hits):
        return None
    j = int(hits[0])
    if j == 0:
        return float(grid[0])
    x0, x1 = grid[j - 1], grid[j]
    y0, y1 = values[j - 1], values[j]
    return float(x1 if y1 == y0 else x0 - y0 * (x1 - x0) / (y1 - y0))


def prospective_rows(hi: np.ndarray, interval_hours: float = 1 / 6,
                     onsets: dict[str, int] | None = None,
                     cutoffs: tuple[float, ...] = (0.25, 0.50, 0.75)) -> list[dict]:
    """Prospective forecasts against end-of-record proxy level, never verified failure.

    Failure level is the median of the final ten valid HI observations. T_act is
    the first post-onset crossing of that proxy. Each model sees only observations
    through its cutoff; remaining observations are held out for RMSE.
    """
    values = np.asarray(hi, dtype=float)
    if onsets is None:
        onsets = {"iforest_6": 627, "rms": 532, "iforest_5": 647}
    if len(values) < 20 or not np.isfinite(values).all():
        raise ValueError("Need at least 20 finite health-index observations")
    failure_level = float(np.median(values[-10:]))
    rows: list[dict] = []
    for onset_name, onset in onsets.items():
        post = values[onset:]
        t_all = np.arange(len(post), dtype=float) * interval_hours
        crossings = np.flatnonzero(post >= failure_level)
        t_act = float(t_all[crossings[0]]) if len(crossings) else None
        for frac in cutoffs:
            cut = min(len(post) - 1, max(MIN_FIT_POINTS - 1, int(np.ceil(frac * len(post))) - 1))
            train_t, train_y = t_all[:cut + 1], post[:cut + 1]
            held_t, held_y = t_all[cut + 1:], post[cut + 1:]
            for fitter in (fit_linear, fit_exponential):
                fit = fitter(train_t, train_y)
                horizon = max(float(t_all[-1]) * EXTRAPOLATION_HORIZON_MULTIPLIER,
                              float(train_t[-1]) + 1.0)
                t_hat = crossing_time(fit, failure_level, 0.0, horizon) if fit.params else None
                rmse = (float(np.sqrt(np.mean((fit.predict(held_t) - held_y) ** 2)))
                        if len(held_y) and fit.params else None)
                rows.append({
                    "onset": onset_name, "onset_index": int(onset),
                    "cutoff": frac, "cutoff_index": int(onset + cut),
                    "model": fit.model, "T_hat": t_hat, "T_act": t_act,
                    "error_h": t_hat - t_act if t_hat is not None and t_act is not None else None,
                    "heldout_rmse": rmse, "fit_status": fit.fit_status,
                    "prospective_valid": t_act is not None and t_act > float(train_t[-1]),
                    "failure_level_proxy": failure_level,
                })
    return rows
