from __future__ import annotations

import math
from decimal import Decimal

from app.polymarket.types import DiscoveredMatch, FootballMarket, MarketFamily


def poisson_pmf(k: int, lam: float) -> float:
    if k < 0 or lam < 0:
        raise ValueError("k and lambda must be non-negative")
    return math.exp(-lam) * (lam**k) / math.factorial(k)


def poisson_cdf(k: int, lam: float) -> float:
    return sum(poisson_pmf(i, lam) for i in range(k + 1))


def p_over_line(line: Decimal, lam: float) -> float:
    """P(goals > line) for an X.5 totals line under Poisson(lambda)."""
    threshold = int(line)
    return 1.0 - poisson_cdf(threshold, lam)


def p_btts(lam_home: float, lam_away: float) -> float:
    """Independent Poisson BTTS: both teams score at least once."""
    return (1.0 - math.exp(-lam_home)) * (1.0 - math.exp(-lam_away))


def fit_lambda_from_over(line: Decimal, p_over: float) -> float | None:
    if p_over <= 0.0 or p_over >= 1.0:
        return None
    low, high = 0.01, 10.0
    target = p_over
    best = None
    for _ in range(48):
        mid = (low + high) / 2.0
        implied = p_over_line(line, mid)
        best = mid
        if implied > target:
            high = mid
        else:
            low = mid
    return best


def fit_total_lambda(match: DiscoveredMatch) -> float | None:
    """Fit one total-goals lambda from available O/U market prices.

    This uses Polymarket prices only. It is not an independent football-stats model.
    """
    samples: list[tuple[Decimal, float]] = []
    for market in match.markets:
        if market.family is not MarketFamily.TOTAL_GOALS or market.line is None:
            continue
        over = _named_price(market, "Over")
        if over is None:
            continue
        p = float(over)
        if 0.05 < p < 0.95:
            samples.append((market.line, p))
    if not samples:
        return None
    estimates = [fit_lambda_from_over(line, p) for line, p in samples]
    valid = [value for value in estimates if value is not None]
    if not valid:
        return None
    return sum(valid) / len(valid)


def poisson_probability(
    market: FootballMarket, outcome: str, total_lambda: float | None
) -> Decimal | None:
    if total_lambda is None:
        return None
    name = outcome.lower()
    if market.family is MarketFamily.TOTAL_GOALS and market.line is not None:
        over = p_over_line(market.line, total_lambda)
        if name == "over":
            return _clamp_prob(over)
        if name == "under":
            return _clamp_prob(1.0 - over)
    if market.family is MarketFamily.BTTS:
        half = total_lambda / 2.0
        yes = p_btts(half, half)
        if name == "yes":
            return _clamp_prob(yes)
        if name == "no":
            return _clamp_prob(1.0 - yes)
    return None


def _named_price(market: FootballMarket, name: str) -> Decimal | None:
    target = name.lower()
    for outcome in market.outcomes:
        if outcome.name.lower() == target:
            return outcome.price
    return None


def _clamp_prob(value: float) -> Decimal:
    bounded = min(0.999, max(0.001, value))
    return Decimal(str(round(bounded, 6)))
