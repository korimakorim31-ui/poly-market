from __future__ import annotations

import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.time import parse_datetime, utcnow
from app.polymarket.classify import classify_market, inspect_market_quality
from app.polymarket.types import (
    CompetitionRef,
    EventRole,
    FootballMarket,
    OutcomeQuote,
    PolymarketEventView,
    SlugParts,
    TeamRef,
)

_SLUG_RE = re.compile(
    r"^(?P<league>[a-z0-9]+)-(?P<home>[a-z0-9]+)-(?P<away>[a-z0-9]+)-"
    r"(?P<date>\d{4}-\d{2}-\d{2})(?:-(?P<suffix>.+))?$",
    re.IGNORECASE,
)

_ROLE_BY_SUFFIX = {
    "more-markets": EventRole.MORE_MARKETS,
    "halftime-result": EventRole.HALFTIME_RESULT,
    "second-half-result": EventRole.SECOND_HALF_RESULT,
    "exact-score": EventRole.EXACT_SCORE,
    "first-to-score": EventRole.FIRST_TO_SCORE,
    "player-props": EventRole.PLAYER_PROPS,
}


def parse_json_list(value: object) -> list[Any] | None:
    """Parse Gamma fields that are either lists or JSON-encoded list strings."""
    if value is None:
        return None
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return None
        if isinstance(parsed, list):
            return parsed
        return None
    return None


def parse_decimal(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return Decimal(text)
        except InvalidOperation:
            return None
    return None


def parse_bool(value: object) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    return None


def as_optional_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def parse_slug_parts(slug: str | None) -> SlugParts:
    if not slug:
        return SlugParts(None, None, None, None, None, matched=False)
    match = _SLUG_RE.match(slug)
    if not match:
        return SlugParts(None, None, None, None, None, matched=False)
    raw_date = match.group("date")
    try:
        parsed_date = date.fromisoformat(raw_date)
    except ValueError:
        parsed_date = None
    return SlugParts(
        league=match.group("league").lower(),
        home_abbr=match.group("home").lower(),
        away_abbr=match.group("away").lower(),
        slug_date=parsed_date,
        suffix=match.group("suffix"),
        matched=True,
    )


def event_role_from_slug(slug: str | None) -> EventRole:
    parts = parse_slug_parts(slug)
    if not parts.matched:
        if slug and slug.endswith("-more-markets"):
            return EventRole.MORE_MARKETS
        return EventRole.UNKNOWN
    if not parts.suffix:
        return EventRole.MAIN
    return _ROLE_BY_SUFFIX.get(parts.suffix.lower(), EventRole.UNKNOWN)


def parse_competition(payload: object) -> CompetitionRef | None:
    if not isinstance(payload, dict):
        return None
    sport_code = as_optional_str(payload.get("sport"))
    name = as_optional_str(payload.get("name"))
    if sport_code is None or name is None:
        return None
    primary = payload.get("primaryTagId")
    series = payload.get("series")
    return CompetitionRef(
        sport_code=sport_code,
        name=name,
        primary_tag_id=as_optional_str(primary),
        series_id=as_optional_str(series),
        tags=as_optional_str(payload.get("tags")),
    )


def parse_team(payload: object) -> TeamRef | None:
    if not isinstance(payload, dict):
        return None
    team_id = as_optional_str(payload.get("id"))
    name = as_optional_str(payload.get("name"))
    if team_id is None or name is None:
        return None
    return TeamRef(
        provider_team_id=team_id,
        name=name,
        abbreviation=as_optional_str(payload.get("abbreviation")),
        league=as_optional_str(payload.get("league")),
        ordering=as_optional_str(payload.get("ordering")),
    )


def _zip_outcomes(
    names: list[Any] | None,
    prices: list[Any] | None,
    token_ids: list[Any] | None,
) -> tuple[tuple[OutcomeQuote, ...], tuple[str, ...]]:
    missing: list[str] = []
    if names is None:
        missing.append("outcomes")
        return (), tuple(missing)
    count = len(names)
    if prices is not None and len(prices) != count:
        missing.append("outcomePrices.length")
    if token_ids is not None and len(token_ids) != count:
        missing.append("clobTokenIds.length")
    quotes: list[OutcomeQuote] = []
    for index, raw_name in enumerate(names):
        name = as_optional_str(raw_name) or f"outcome_{index}"
        price = parse_decimal(prices[index]) if prices is not None and index < len(prices) else None
        token = (
            as_optional_str(token_ids[index])
            if token_ids is not None and index < len(token_ids)
            else None
        )
        if prices is None:
            missing.append(f"outcomePrices[{index}]")
        quotes.append(OutcomeQuote(name=name, token_id=token, price=price))
    # Deduplicate missing labels while preserving order.
    seen: set[str] = set()
    unique_missing = []
    for item in missing:
        if item not in seen:
            seen.add(item)
            unique_missing.append(item)
    return tuple(quotes), tuple(unique_missing)


def parse_market(payload: object, *, event_id: str) -> FootballMarket | None:
    if not isinstance(payload, dict):
        return None
    market_id = as_optional_str(payload.get("id"))
    question = as_optional_str(payload.get("question"))
    if market_id is None or question is None:
        return None

    names = parse_json_list(payload.get("outcomes"))
    prices = parse_json_list(payload.get("outcomePrices"))
    token_ids = parse_json_list(payload.get("clobTokenIds"))
    outcomes, outcome_missing = _zip_outcomes(names, prices, token_ids)
    sports_type = as_optional_str(payload.get("sportsMarketType"))
    line = parse_decimal(payload.get("line"))
    family = classify_market(
        sports_market_type=sports_type,
        question=question,
        group_item_title=as_optional_str(payload.get("groupItemTitle")),
        line=line,
        outcomes=outcomes,
    )
    quality = inspect_market_quality(
        family=family,
        sports_market_type=sports_type,
        line=line,
        outcomes=outcomes,
        extra_missing=outcome_missing,
    )
    return FootballMarket(
        market_id=market_id,
        event_id=event_id,
        question=question,
        slug=as_optional_str(payload.get("slug")),
        condition_id=as_optional_str(payload.get("conditionId")),
        sports_market_type=sports_type,
        family=family,
        line=line,
        group_item_title=as_optional_str(payload.get("groupItemTitle")),
        outcomes=outcomes,
        volume=parse_decimal(payload.get("volume")),
        liquidity=parse_decimal(payload.get("liquidity")),
        spread=parse_decimal(payload.get("spread")),
        best_bid=parse_decimal(payload.get("bestBid")),
        best_ask=parse_decimal(payload.get("bestAsk")),
        last_trade_price=parse_decimal(payload.get("lastTradePrice")),
        accepting_orders=parse_bool(payload.get("acceptingOrders")),
        active=parse_bool(payload.get("active")),
        closed=parse_bool(payload.get("closed")),
        fetched_at=utcnow(),
        quality=quality,
    )


def parse_event(payload: object) -> PolymarketEventView | None:
    if not isinstance(payload, dict):
        return None
    event_id = as_optional_str(payload.get("id"))
    title = as_optional_str(payload.get("title"))
    if event_id is None or title is None:
        return None

    slug = as_optional_str(payload.get("slug"))
    raw_markets = payload.get("markets")
    markets: list[FootballMarket] = []
    if isinstance(raw_markets, list):
        for item in raw_markets:
            parsed = parse_market(item, event_id=event_id)
            if parsed is not None:
                markets.append(parsed)

    raw_teams = payload.get("teams")
    teams: list[TeamRef] = []
    if isinstance(raw_teams, list):
        for item in raw_teams:
            team = parse_team(item)
            if team is not None:
                teams.append(team)

    missing: list[str] = []
    game_id = as_optional_str(payload.get("gameId"))
    if game_id is None:
        missing.append("gameId")
    if not teams:
        missing.append("teams")
    sport = parse_competition(payload.get("sport"))
    if sport is None:
        missing.append("sport")

    notes: list[str] = []
    if raw_markets is None:
        notes.append("markets_absent_from_payload")
    elif not isinstance(raw_markets, list):
        notes.append("markets_not_a_list")

    quality_complete = not missing
    return PolymarketEventView(
        event_id=event_id,
        slug=slug,
        title=title,
        role=event_role_from_slug(slug),
        game_id=game_id,
        active=parse_bool(payload.get("active")),
        closed=parse_bool(payload.get("closed")),
        volume=parse_decimal(payload.get("volume")),
        liquidity=parse_decimal(payload.get("liquidity")),
        start_at=parse_datetime(payload.get("startDate")),
        end_at=parse_datetime(payload.get("endDate")),
        sport=sport,
        teams=tuple(teams),
        markets=tuple(markets),
        fetched_at=utcnow(),
        quality=inspect_event_quality(
            missing=tuple(missing),
            notes=tuple(notes),
            complete=quality_complete,
        ),
    )


def inspect_event_quality(
    *, missing: tuple[str, ...], notes: tuple[str, ...], complete: bool
) -> Any:
    from app.polymarket.types import DataQuality

    return DataQuality(complete=complete, missing_fields=missing, notes=notes)


def is_soccer_sport(payload: object, soccer_tag_id: str) -> bool:
    if not isinstance(payload, dict):
        return False
    tags = as_optional_str(payload.get("tags")) or ""
    parts = {part.strip() for part in tags.split(",") if part.strip()}
    return soccer_tag_id in parts


def extract_event_list(payload: object) -> tuple[list[dict[str, Any]], str | None]:
    """Normalize /events and /events/keyset responses."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)], None
    if isinstance(payload, dict):
        events = payload.get("events")
        if isinstance(events, list):
            cursor = as_optional_str(payload.get("next_cursor"))
            return [item for item in events if isinstance(item, dict)], cursor
    return [], None
