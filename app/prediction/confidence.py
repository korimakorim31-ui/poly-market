from __future__ import annotations

import math
from decimal import Decimal

from app.polymarket.types import FootballMarket
from app.prediction.types import ConfidenceBreakdown


def score_confidence(
    *,
    market: FootballMarket,
    market_probability: Decimal,
    model_probability: Decimal | None,
) -> ConfidenceBreakdown:
    completeness = _completeness(market)
    liquidity = _liquidity_score(market.liquidity)
    spread = _spread_score(market.spread)
    agreement = None
    if model_probability is not None:
        gap = abs(float(model_probability) - float(market_probability))
        agreement = Decimal(str(round(max(0.0, 10.0 - gap * 40.0), 2)))

    parts: list[Decimal] = [completeness]
    if liquidity is not None:
        parts.append(liquidity)
    if spread is not None:
        parts.append(spread)
    if agreement is not None:
        parts.append(agreement)
    final = sum(parts, start=Decimal("0")) / Decimal(len(parts))
    return ConfidenceBreakdown(
        data_completeness=completeness,
        liquidity=liquidity,
        spread=spread,
        model_agreement=agreement,
        final=_clamp(final),
    )


def _completeness(market: FootballMarket) -> Decimal:
    score = Decimal("10")
    if not market.quality.complete:
        score -= Decimal("2") * Decimal(min(3, len(market.quality.missing_fields)))
    if market.liquidity is None:
        score -= Decimal("1.5")
    if market.spread is None:
        score -= Decimal("1")
    return _clamp(score)


def _liquidity_score(liquidity: Decimal | None) -> Decimal | None:
    if liquidity is None:
        return None
    value = float(liquidity)
    if value <= 0:
        return Decimal("1.0")
    # log10 scale: 10 -> ~4, 100 -> ~6, 1000 -> ~8, 10000+ -> 10
    scored = 2.0 + math.log10(value + 1.0) * 2.0
    return _clamp(Decimal(str(round(scored, 2))))


def _spread_score(spread: Decimal | None) -> Decimal | None:
    if spread is None:
        return None
    width = float(spread)
    if width <= 0:
        return Decimal("10")
    scored = 10.0 - min(9.0, width * 40.0)
    return _clamp(Decimal(str(round(scored, 2))))


def _clamp(value: Decimal) -> Decimal:
    if value < 0:
        return Decimal("0.0")
    if value > 10:
        return Decimal("10.0")
    return value.quantize(Decimal("0.1"))
