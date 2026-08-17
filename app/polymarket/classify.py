from __future__ import annotations

import re
from decimal import Decimal

from app.polymarket.types import DataQuality, FootballMarket, MarketFamily, OutcomeQuote

_OFFICIAL_TYPE_TO_FAMILY: dict[str, MarketFamily] = {
    "totals": MarketFamily.TOTAL_GOALS,
    "both_teams_to_score": MarketFamily.BTTS,
    "both_teams_to_score_first_half": MarketFamily.FIRST_HALF_BTTS,
    "both_teams_to_score_second_half": MarketFamily.SECOND_HALF_BTTS,
    "first_half_totals": MarketFamily.FIRST_HALF_TOTALS,
    "second_half_totals": MarketFamily.SECOND_HALF_TOTALS,
    "soccer_team_totals": MarketFamily.TEAM_TOTALS,
    "moneyline": MarketFamily.MONEYLINE,
    "spreads": MarketFamily.SPREAD,
    "correct_score": MarketFamily.EXACT_SCORE,
    "firsts": MarketFamily.FIRST_TO_SCORE,
}

_TOTALS_QUESTION_RE = re.compile(
    r"\bO/?U\s+(?P<line>\d+(?:\.\d+)?)\b",
    re.IGNORECASE,
)
_BTTS_RE = re.compile(r"both teams to score", re.IGNORECASE)


def classify_market(
    *,
    sports_market_type: str | None,
    question: str,
    group_item_title: str | None,
    line: Decimal | None,
    outcomes: tuple[OutcomeQuote, ...],
) -> MarketFamily:
    """Classify using official sportsMarketType first; question text is fallback only."""
    if sports_market_type:
        official = _OFFICIAL_TYPE_TO_FAMILY.get(sports_market_type)
        if official is not None:
            return official
        return MarketFamily.OTHER

    names = {outcome.name.lower() for outcome in outcomes}
    if "over" in names and "under" in names:
        if _looks_like_first_half(question, group_item_title):
            return MarketFamily.FIRST_HALF_TOTALS
        if _looks_like_second_half(question, group_item_title):
            return MarketFamily.SECOND_HALF_TOTALS
        if _TOTALS_QUESTION_RE.search(question) or line is not None:
            return MarketFamily.TOTAL_GOALS
    if _BTTS_RE.search(question):
        if _looks_like_first_half(question, group_item_title):
            return MarketFamily.FIRST_HALF_BTTS
        if _looks_like_second_half(question, group_item_title):
            return MarketFamily.SECOND_HALF_BTTS
        return MarketFamily.BTTS
    return MarketFamily.UNKNOWN


def inspect_market_quality(
    *,
    family: MarketFamily,
    sports_market_type: str | None,
    line: Decimal | None,
    outcomes: tuple[OutcomeQuote, ...],
    extra_missing: tuple[str, ...] = (),
) -> DataQuality:
    missing = list(extra_missing)
    notes: list[str] = []
    if not outcomes:
        missing.append("outcomes")
    if sports_market_type is None:
        notes.append("sportsMarketType_absent_used_fallback_or_unknown")
    needs_line = {
        MarketFamily.TOTAL_GOALS,
        MarketFamily.FIRST_HALF_TOTALS,
        MarketFamily.TEAM_TOTALS,
    }
    if family in needs_line:
        if line is None:
            missing.append("line")
    if family is MarketFamily.UNKNOWN:
        notes.append("unclassified_market")
    complete = not missing
    return DataQuality(complete=complete, missing_fields=tuple(missing), notes=tuple(notes))


def implied_probability(market: FootballMarket, outcome_name: str) -> Decimal | None:
    target = outcome_name.lower()
    for outcome in market.outcomes:
        if outcome.name.lower() == target:
            return outcome.price
    return None


def _looks_like_first_half(question: str, group_item_title: str | None) -> bool:
    blob = f"{question} {group_item_title or ''}".lower()
    return "first half" in blob or "1st half" in blob or "halftime" in blob


def _looks_like_second_half(question: str, group_item_title: str | None) -> bool:
    blob = f"{question} {group_item_title or ''}".lower()
    return "second half" in blob or "2nd half" in blob
