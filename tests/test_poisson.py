from __future__ import annotations

from decimal import Decimal

from app.prediction.poisson import fit_lambda_from_over, p_btts, p_over_line, poisson_pmf


def test_poisson_pmf_sums_to_one() -> None:
    total = sum(poisson_pmf(k, 2.4) for k in range(0, 20))
    assert abs(total - 1.0) < 1e-6


def test_over_25_increases_with_lambda() -> None:
    low = p_over_line(Decimal("2.5"), 1.5)
    high = p_over_line(Decimal("2.5"), 3.2)
    assert high > low
    assert 0 < low < 1


def test_fit_lambda_recovers_over_price() -> None:
    target = 0.62
    fitted = fit_lambda_from_over(Decimal("2.5"), target)
    assert fitted is not None
    assert abs(p_over_line(Decimal("2.5"), fitted) - target) < 0.01


def test_btts_independent_split() -> None:
    assert 0 < p_btts(1.2, 1.2) < 1
    assert p_btts(0.0, 2.0) == 0.0
