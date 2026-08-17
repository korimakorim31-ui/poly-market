from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

SOCCER_TAG_SLUG = "soccer"
# Verified live via GET https://gamma-api.polymarket.com/tags/slug/soccer
VERIFIED_SOCCER_TAG_ID = "100350"


class MarketFamily(StrEnum):
    TOTAL_GOALS = "total_goals"
    BTTS = "both_teams_to_score"
    FIRST_HALF_TOTALS = "first_half_totals"
    FIRST_HALF_BTTS = "first_half_btts"
    SECOND_HALF_TOTALS = "second_half_totals"
    SECOND_HALF_BTTS = "second_half_btts"
    TEAM_TOTALS = "team_totals"
    MONEYLINE = "moneyline"
    SPREAD = "spreads"
    EXACT_SCORE = "exact_score"
    FIRST_TO_SCORE = "first_to_score"
    OTHER = "other"
    UNKNOWN = "unknown"


GOAL_MARKET_FAMILIES = frozenset(
    {
        MarketFamily.TOTAL_GOALS,
        MarketFamily.BTTS,
        MarketFamily.FIRST_HALF_TOTALS,
        MarketFamily.FIRST_HALF_BTTS,
        MarketFamily.SECOND_HALF_TOTALS,
        MarketFamily.SECOND_HALF_BTTS,
        MarketFamily.TEAM_TOTALS,
    }
)


class EventRole(StrEnum):
    MAIN = "main"
    MORE_MARKETS = "more_markets"
    HALFTIME_RESULT = "halftime_result"
    SECOND_HALF_RESULT = "second_half_result"
    EXACT_SCORE = "exact_score"
    FIRST_TO_SCORE = "first_to_score"
    PLAYER_PROPS = "player_props"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class DataQuality:
    complete: bool
    missing_fields: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OutcomeQuote:
    name: str
    token_id: str | None
    price: Decimal | None


@dataclass(frozen=True, slots=True)
class TeamRef:
    provider_team_id: str
    name: str
    abbreviation: str | None
    league: str | None
    ordering: str | None


@dataclass(frozen=True, slots=True)
class CompetitionRef:
    sport_code: str
    name: str
    primary_tag_id: str | None
    series_id: str | None
    tags: str | None


@dataclass(frozen=True, slots=True)
class SlugParts:
    league: str | None
    home_abbr: str | None
    away_abbr: str | None
    slug_date: date | None
    suffix: str | None
    matched: bool


@dataclass(frozen=True, slots=True)
class FootballMarket:
    market_id: str
    event_id: str
    question: str
    slug: str | None
    condition_id: str | None
    sports_market_type: str | None
    family: MarketFamily
    line: Decimal | None
    group_item_title: str | None
    outcomes: tuple[OutcomeQuote, ...]
    volume: Decimal | None
    liquidity: Decimal | None
    spread: Decimal | None
    best_bid: Decimal | None
    best_ask: Decimal | None
    last_trade_price: Decimal | None
    accepting_orders: bool | None
    active: bool | None
    closed: bool | None
    fetched_at: datetime
    quality: DataQuality


@dataclass(frozen=True, slots=True)
class OrderBookLevel:
    price: Decimal
    size: Decimal


@dataclass(frozen=True, slots=True)
class OrderBookSnapshot:
    token_id: str
    outcome_name: str | None
    condition_id: str | None
    collected_at: datetime
    bids: tuple[OrderBookLevel, ...]
    asks: tuple[OrderBookLevel, ...]
    best_bid: Decimal | None
    best_ask: Decimal | None
    spread: Decimal | None
    bid_depth: Decimal | None
    ask_depth: Decimal | None
    last_trade_price: Decimal | None
    tick_size: Decimal | None
    min_order_size: Decimal | None
    book_hash: str | None
    quality: DataQuality


@dataclass(frozen=True, slots=True)
class PolymarketEventView:
    event_id: str
    slug: str | None
    title: str
    role: EventRole
    game_id: str | None
    active: bool | None
    closed: bool | None
    volume: Decimal | None
    liquidity: Decimal | None
    start_at: datetime | None
    end_at: datetime | None
    sport: CompetitionRef | None
    teams: tuple[TeamRef, ...]
    markets: tuple[FootballMarket, ...]
    fetched_at: datetime
    quality: DataQuality


@dataclass(frozen=True, slots=True)
class DiscoveredMatch:
    game_id: str
    title: str
    slug: str | None
    home: TeamRef | None
    away: TeamRef | None
    competition: CompetitionRef | None
    scheduled_end_at: datetime | None
    slug_date: date | None
    identity_uncertain: bool
    events: tuple[PolymarketEventView, ...]
    markets: tuple[FootballMarket, ...]
    order_books: tuple[OrderBookSnapshot, ...] = ()
    quality: DataQuality = field(
        default_factory=lambda: DataQuality(complete=False, missing_fields=("not-built",))
    )


@dataclass(frozen=True, slots=True)
class DiscoverySummary:
    soccer_leagues: int
    soccer_tag_id: str
    listed_events: int
    match_events: int
    non_match_events_skipped: int
    matches: tuple[DiscoveredMatch, ...]
    collected_at: datetime
    warnings: tuple[str, ...] = ()
