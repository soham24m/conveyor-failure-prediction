import numpy as np

from src.rul.bearing_life import l10_hours, l10_million_revs
from src.rul.degradation import exponential_damage, fit_exponential, prospective_rows


def test_exponential_fit_recovers_noise_free_parameters():
    t = np.linspace(0, 8, 80)
    expected = (0.4, 0.2, 0.12)
    fit = fit_exponential(t, exponential_damage(t, *expected))
    assert fit.fit_status == "ok"
    assert np.allclose(fit.params, expected, rtol=1e-3, atol=1e-4)


def test_exponential_fit_recovers_parameters_with_small_noise():
    t = np.linspace(0, 8, 80)
    y = exponential_damage(t, 0.4, 0.2, 0.12) + 0.001 * np.sin(3 * t)
    fit = fit_exponential(t, y)
    assert fit.fit_status == "ok"
    assert np.allclose(fit.params, (0.4, 0.2, 0.12), rtol=0.05, atol=0.01)


def test_exponential_bounds_keep_growth_rate_positive():
    t = np.linspace(0, 5, 30)
    fit = fit_exponential(t, 0.2 + 0.1 * np.exp(0.15 * t))
    assert fit.params is not None
    assert fit.params[1] > 0
    assert fit.params[2] > 0


def test_prospective_test_finds_known_actual_proxy_crossing():
    # End proxy is 10; the series first reaches it at absolute index 40.
    hi = np.r_[np.linspace(0, 9.75, 40), np.full(10, 10.0)]
    rows = prospective_rows(hi, interval_hours=1.0, onsets={"test": 10}, cutoffs=(0.5,))
    assert rows
    assert all(row["T_act"] == 30.0 for row in rows)
    assert all(row["onset"] == "test" for row in rows)


def test_bearing_life_ball_bearing_reference_case():
    assert l10_million_revs(2, 1, 3) == 8
    assert np.isclose(l10_hours(2, 1, 2000, 3), 66.6666666667)
