from __future__ import annotations

from collections import defaultdict

from app.config.settings import Settings
from app.core.logging import get_logger
from app.core.time import utcnow
from app.polymarket.classify import implied_probability
from app.polymarket.clob import ClobClient
from app.polymarket.gamma import GammaClient
from app.polymarket.parse import parse_event, parse_slug_parts
from app.polymarket.types import (
    GOAL_MARKET_FAMILIES,
    CompetitionRef,
    DataQuality,
    DiscoveredMatch,
    DiscoverySummary,
    EventRole,
    FootballMarket,
    OrderBookSnapshot,
    PolymarketEventView,
    TeamRef,
)

logger = get_logger("polymarket.discovery")


class FootballDiscoveryService:
    """Discover every soccer match on Polymarket and collect its markets."""

    def __init__(
        self,
        settings: Settings,
        gamma: GammaClient,
        clob: ClobClient | None = None,
    ) -> None:
        self.settings = settings
        self.gamma = gamma
        self.clob = clob

    async def discover(self) -> DiscoverySummary:
        collected_at = utcnow()
        warnings: list[str] = []

        soccer_tag_id, resolved = await self.gamma.resolve_soccer_tag_id()
        if not resolved:
            warnings.append(
                "soccer tag resolved from configured fallback "
                f"{soccer_tag_id}, not live /tags lookup"
            )

        soccer_sports = await self.gamma.list_soccer_sports(soccer_tag_id)
        logger.info("soccer_leagues_discovered", count=len(soccer_sports), tag_id=soccer_tag_id)

        listed = await self.gamma.iter_events(
            tag_id=soccer_tag_id,
            closed=False,
            active=True,
            page_size=100,
            max_events=self.settings.polymarket_max_events_per_run,
        )
        parsed_listed = [event for item in listed if (event := parse_event(item)) is not None]
        match_events = [event for event in parsed_listed if event.game_id]
        skipped = len(parsed_listed) - len(match_events)

        by_game: dict[str, list[PolymarketEventView]] = defaultdict(list)
        for event in match_events:
            assert event.game_id is not None
            by_game[event.game_id].append(event)

        matches: list[DiscoveredMatch] = []
        for game_id, seed_events in by_game.items():
            companion_payloads = await self.gamma.list_events_for_game(game_id)
            companions = [
                parsed
                for item in companion_payloads
                if (parsed := parse_event(item)) is not None
            ]
            merged = _merge_events(seed_events + companions)
            match = assemble_match(game_id, merged)
            if self.settings.polymarket_fetch_order_books and self.clob is not None:
                books = await self._collect_order_books(match.markets)
                match = DiscoveredMatch(
                    game_id=match.game_id,
                    title=match.title,
                    slug=match.slug,
                    home=match.home,
                    away=match.away,
                    competition=match.competition,
                    scheduled_end_at=match.scheduled_end_at,
                    slug_date=match.slug_date,
                    identity_uncertain=match.identity_uncertain,
                    events=match.events,
                    markets=match.markets,
                    order_books=books,
                    quality=match.quality,
                )
            matches.append(match)

        matches.sort(key=lambda item: (item.scheduled_end_at or collected_at, item.title))
        return DiscoverySummary(
            soccer_leagues=len(soccer_sports),
            soccer_tag_id=soccer_tag_id,
            listed_events=len(parsed_listed),
            match_events=len(match_events),
            non_match_events_skipped=skipped,
            matches=tuple(matches),
            collected_at=collected_at,
            warnings=tuple(warnings),
        )

    async def _collect_order_books(
        self, markets: tuple[FootballMarket, ...]
    ) -> tuple[OrderBookSnapshot, ...]:
        if self.clob is None:
            return ()
        snapshots: list[OrderBookSnapshot] = []
        for market in markets:
            if market.family not in GOAL_MARKET_FAMILIES:
                continue
            for outcome in market.outcomes:
                if not outcome.token_id:
                    continue
                try:
                    book = await self.clob.get_order_book(outcome.token_id, outcome.name)
                except Exception:
                    logger.warning(
                        "order_book_fetch_failed",
                        market_id=market.market_id,
                        outcome=outcome.name,
                    )
                    continue
                snapshots.append(book)
        return tuple(snapshots)


def _merge_events(events: list[PolymarketEventView]) -> tuple[PolymarketEventView, ...]:
    by_id: dict[str, PolymarketEventView] = {}
    for event in events:
        existing = by_id.get(event.event_id)
        if existing is None or (not existing.markets and event.markets):
            by_id[event.event_id] = event
    return tuple(by_id.values())


def assemble_match(game_id: str, events: tuple[PolymarketEventView, ...]) -> DiscoveredMatch:
    main = _select_main_event(events)
    home, away = _home_away(events)
    competition = _first_competition(events)
    slug = main.slug if main else (events[0].slug if events else None)
    slug_parts = parse_slug_parts(slug)
    title = _match_title(main, home, away, events)
    missing: list[str] = []
    notes: list[str] = []
    if home is None:
        missing.append("home_team")
    if away is None:
        missing.append("away_team")
    if competition is None:
        missing.append("competition")
    if main is None:
        notes.append("no_main_event_slug")

    markets = tuple(market for event in events for market in event.markets)
    identity_uncertain = home is None or away is None
    return DiscoveredMatch(
        game_id=game_id,
        title=title,
        slug=slug_parts.matched and slug or (main.slug if main else slug),
        home=home,
        away=away,
        competition=competition,
        scheduled_end_at=main.end_at if main else (events[0].end_at if events else None),
        slug_date=slug_parts.slug_date,
        identity_uncertain=identity_uncertain,
        events=events,
        markets=markets,
        quality=DataQuality(
            complete=not missing,
            missing_fields=tuple(missing),
            notes=tuple(notes),
        ),
    )


def _select_main_event(events: tuple[PolymarketEventView, ...]) -> PolymarketEventView | None:
    for event in events:
        if event.role is EventRole.MAIN:
            return event
    return events[0] if events else None


def _home_away(
    events: tuple[PolymarketEventView, ...],
) -> tuple[TeamRef | None, TeamRef | None]:
    for event in events:
        home = next((team for team in event.teams if (team.ordering or "").lower() == "home"), None)
        away = next((team for team in event.teams if (team.ordering or "").lower() == "away"), None)
        if home or away:
            if home is None and len(event.teams) >= 1:
                home = event.teams[0]
            if away is None and len(event.teams) >= 2:
                away = event.teams[1]
            return home, away
        if len(event.teams) >= 2:
            return event.teams[0], event.teams[1]
    return None, None


def _first_competition(events: tuple[PolymarketEventView, ...]) -> CompetitionRef | None:
    for event in events:
        if event.sport is not None:
            return event.sport
    return None


def _match_title(
    main: PolymarketEventView | None,
    home: TeamRef | None,
    away: TeamRef | None,
    events: tuple[PolymarketEventView, ...],
) -> str:
    if home and away:
        return f"{home.name} vs {away.name}"
    if main:
        return main.title.split(" - ")[0]
    if events:
        return events[0].title.split(" - ")[0]
    return "Unknown match"


def summarize_goal_markets(match: DiscoveredMatch) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for market in match.markets:
        if market.family not in GOAL_MARKET_FAMILIES:
            continue
        row: dict[str, object] = {
            "market_id": market.market_id,
            "family": market.family.value,
            "question": market.question,
            "line": str(market.line) if market.line is not None else None,
            "sports_market_type": market.sports_market_type,
            "complete": market.quality.complete,
        }
        for outcome in market.outcomes:
            row[f"p_{outcome.name.lower().replace(' ', '_')}"] = (
                str(outcome.price) if outcome.price is not None else None
            )
        over = implied_probability(market, "Over")
        under = implied_probability(market, "Under")
        if over is not None:
            row["p_over"] = str(over)
        if under is not None:
            row["p_under"] = str(under)
        rows.append(row)
    return rows
