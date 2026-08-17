from __future__ import annotations

from decimal import Decimal

from app.core.time import utcnow
from app.polymarket.types import (
    GOAL_MARKET_FAMILIES,
    DiscoveredMatch,
    FootballMarket,
    MarketFamily,
)
from app.prediction.confidence import score_confidence
from app.prediction.labels import selection_label
from app.prediction.poisson import fit_total_lambda, poisson_probability
from app.prediction.types import MatchPrediction, ModelBreakdown, SkipDecision

PREFERRED_FAMILIES = (
    MarketFamily.TOTAL_GOALS,
    MarketFamily.BTTS,
    MarketFamily.FIRST_HALF_TOTALS,
    MarketFamily.TEAM_TOTALS,
)


def decide_prediction(match: DiscoveredMatch) -> MatchPrediction | SkipDecision:
    if match.identity_uncertain or match.home is None or match.away is None:
        return SkipDecision(match, "match_identity_uncertain")
    if match.home.name == match.away.name:
        return SkipDecision(match, "home_and_away_identical")

    lambda_total = fit_total_lambda(match)
    candidates: list[MatchPrediction] = []
    for market in match.markets:
        if market.family not in GOAL_MARKET_FAMILIES:
            continue
        if market.closed:
            continue
        built = _candidate(match, market, lambda_total)
        if built is not None:
            candidates.append(built)

    if not candidates:
        return SkipDecision(match, "no_complete_goal_market")

    candidates.sort(key=_rank, reverse=True)
    return candidates[0]


def _candidate(
    match: DiscoveredMatch,
    market: FootballMarket,
    lambda_total: float | None,
) -> MatchPrediction | None:
    if not market.outcomes:
        return None
    if _looks_untraded(market):
        return None

    best: MatchPrediction | None = None
    for outcome in market.outcomes:
        if outcome.price is None:
            continue
        if outcome.price <= 0 or outcome.price >= 1:
            continue
        poisson = poisson_probability(market, outcome.name, lambda_total)
        ensemble = _ensemble(outcome.price, poisson)
        edge = ensemble - outcome.price
        confidence = score_confidence(
            market=market,
            market_probability=outcome.price,
            model_probability=poisson,
        )
        prediction = MatchPrediction(
            game_id=match.game_id,
            match_title=match.title,
            market=market,
            family=market.family,
            selection_label=selection_label(market, outcome.name),
            selected_outcome=outcome.name,
            market_probability=outcome.price,
            model_probability=ensemble,
            edge=edge,
            confidence=confidence.final,
            models=ModelBreakdown(
                market_implied=outcome.price,
                poisson=poisson,
                ensemble=ensemble,
            ),
            confidence_parts=confidence,
            quality=market.quality,
            created_at=utcnow(),
        )
        if best is None or _rank(prediction) > _rank(best):
            best = prediction
    return best


def _ensemble(market_price: Decimal, poisson: Decimal | None) -> Decimal:
    if poisson is None:
        return market_price
    # Free stack has no independent football feed. Blend lightly toward Poisson
    # consistency instead of pretending we have xG/lineups.
    blended = (Decimal("0.65") * market_price) + (Decimal("0.35") * poisson)
    return blended.quantize(Decimal("0.000001"))


def _rank(prediction: MatchPrediction) -> tuple[Decimal, Decimal, Decimal]:
    family_bonus = Decimal("1") if prediction.family in PREFERRED_FAMILIES else Decimal("0")
    return (
        prediction.confidence + family_bonus,
        prediction.edge,
        prediction.market.liquidity or Decimal("0"),
    )


def _looks_untraded(market: FootballMarket) -> bool:
    prices = [outcome.price for outcome in market.outcomes if outcome.price is not None]
    if len(prices) >= 2 and all(price == Decimal("0.5") for price in prices):
        volume = market.volume or Decimal("0")
        if volume <= 0:
            return True
    return False
