from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utcnow
from app.database.models import (
    Competition,
    Match,
    PolymarketEvent,
    PolymarketMarket,
    PolymarketOrderBook,
    PolymarketPrice,
    Team,
)
from app.polymarket.types import (
    CompetitionRef,
    DiscoveredMatch,
    DiscoverySummary,
    FootballMarket,
    OrderBookSnapshot,
    PolymarketEventView,
    TeamRef,
)


async def persist_discovery(session: AsyncSession, summary: DiscoverySummary) -> int:
    stored = 0
    for match in summary.matches:
        await upsert_match(session, match)
        stored += 1
    return stored


async def upsert_match(session: AsyncSession, discovered: DiscoveredMatch) -> Match:
    now = utcnow()
    competition = None
    if discovered.competition is not None:
        competition = await upsert_competition(session, discovered.competition)
    home = await upsert_team(session, discovered.home) if discovered.home else None
    away = await upsert_team(session, discovered.away) if discovered.away else None

    result = await session.execute(select(Match).where(Match.game_id == discovered.game_id))
    match = result.scalar_one_or_none()
    if match is None:
        match = Match(
            game_id=discovered.game_id,
            title=discovered.title,
            slug=discovered.slug,
            first_seen_at=now,
            last_seen_at=now,
            status="discovered",
        )
        session.add(match)
    match.title = discovered.title
    match.slug = discovered.slug
    match.competition_id = competition.id if competition else None
    match.home_team_id = home.id if home else None
    match.away_team_id = away.id if away else None
    match.scheduled_end_at = discovered.scheduled_end_at
    match.slug_date = discovered.slug_date
    match.identity_uncertain = discovered.identity_uncertain
    match.last_seen_at = now
    await session.flush()

    event_rows: dict[str, PolymarketEvent] = {}
    for event in discovered.events:
        event_rows[event.event_id] = await upsert_event(session, match, event)

    for market in discovered.markets:
        event_row = event_rows.get(market.event_id)
        await upsert_market(session, match, event_row, market)

    market_rows = await _markets_by_token(session, match.id)
    for book in discovered.order_books:
        market_row = market_rows.get(book.token_id)
        if market_row is None:
            continue
        await insert_order_book(session, market_row, book)
    return match


async def upsert_competition(session: AsyncSession, ref: CompetitionRef) -> Competition:
    now = utcnow()
    result = await session.execute(
        select(Competition).where(Competition.sport_code == ref.sport_code)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = Competition(
            sport_code=ref.sport_code,
            name=ref.name,
            first_seen_at=now,
            last_seen_at=now,
        )
        session.add(row)
    row.name = ref.name
    row.primary_tag_id = ref.primary_tag_id
    row.series_id = ref.series_id
    row.tags = ref.tags
    row.last_seen_at = now
    await session.flush()
    return row


async def upsert_team(session: AsyncSession, ref: TeamRef) -> Team:
    now = utcnow()
    result = await session.execute(
        select(Team).where(
            Team.provider == "polymarket",
            Team.provider_team_id == ref.provider_team_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = Team(
            provider="polymarket",
            provider_team_id=ref.provider_team_id,
            name=ref.name,
            first_seen_at=now,
            last_seen_at=now,
        )
        session.add(row)
    row.name = ref.name
    row.abbreviation = ref.abbreviation
    row.league = ref.league
    row.last_seen_at = now
    await session.flush()
    return row


async def upsert_event(
    session: AsyncSession,
    match: Match,
    event: PolymarketEventView,
) -> PolymarketEvent:
    now = utcnow()
    result = await session.execute(
        select(PolymarketEvent).where(PolymarketEvent.polymarket_event_id == event.event_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = PolymarketEvent(
            polymarket_event_id=event.event_id,
            title=event.title,
            first_seen_at=now,
            last_seen_at=now,
            fetched_at=event.fetched_at,
        )
        session.add(row)
    row.match_id = match.id
    row.slug = event.slug
    row.title = event.title
    row.event_role = event.role.value
    row.game_id = event.game_id
    row.active = event.active
    row.closed = event.closed
    row.volume = event.volume
    row.liquidity = event.liquidity
    row.start_at = event.start_at
    row.end_at = event.end_at
    row.fetched_at = event.fetched_at
    row.last_seen_at = now
    await session.flush()
    return row


async def upsert_market(
    session: AsyncSession,
    match: Match,
    event_row: PolymarketEvent | None,
    market: FootballMarket,
) -> PolymarketMarket:
    now = utcnow()
    result = await session.execute(
        select(PolymarketMarket).where(PolymarketMarket.polymarket_market_id == market.market_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = PolymarketMarket(
            polymarket_market_id=market.market_id,
            question=market.question,
            family=market.family.value,
            first_seen_at=now,
            last_seen_at=now,
            fetched_at=market.fetched_at,
        )
        session.add(row)
    row.event_id = event_row.id if event_row else None
    row.match_id = match.id
    row.condition_id = market.condition_id
    row.slug = market.slug
    row.question = market.question
    row.sports_market_type = market.sports_market_type
    row.family = market.family.value
    row.line = market.line
    row.group_item_title = market.group_item_title
    row.outcomes_json = [
        {
            "name": outcome.name,
            "token_id": outcome.token_id,
            "price": _dec_str(outcome.price),
        }
        for outcome in market.outcomes
    ]
    row.accepting_orders = market.accepting_orders
    row.active = market.active
    row.closed = market.closed
    row.volume = market.volume
    row.liquidity = market.liquidity
    row.spread = market.spread
    row.data_complete = market.quality.complete
    row.fetched_at = market.fetched_at
    row.last_seen_at = now
    await session.flush()

    session.add(
        PolymarketPrice(
            market_id=row.id,
            collected_at=market.fetched_at,
            source="gamma",
            best_bid=market.best_bid,
            best_ask=market.best_ask,
            last_trade_price=market.last_trade_price,
            spread=market.spread,
            volume=market.volume,
            liquidity=market.liquidity,
            outcome_prices_json=[
                {"name": outcome.name, "price": _dec_str(outcome.price)}
                for outcome in market.outcomes
            ],
        )
    )
    return row


async def insert_order_book(
    session: AsyncSession,
    market: PolymarketMarket,
    book: OrderBookSnapshot,
) -> PolymarketOrderBook:
    row = PolymarketOrderBook(
        market_id=market.id,
        token_id=book.token_id,
        outcome_name=book.outcome_name,
        collected_at=book.collected_at,
        condition_id=book.condition_id,
        best_bid=book.best_bid,
        best_ask=book.best_ask,
        spread=book.spread,
        bid_depth=book.bid_depth,
        ask_depth=book.ask_depth,
        last_trade_price=book.last_trade_price,
        tick_size=book.tick_size,
        min_order_size=book.min_order_size,
        book_hash=book.book_hash,
        bids_json=[{"price": str(level.price), "size": str(level.size)} for level in book.bids],
        asks_json=[{"price": str(level.price), "size": str(level.size)} for level in book.asks],
    )
    session.add(row)
    return row


async def _markets_by_token(session: AsyncSession, match_id: int) -> dict[str, PolymarketMarket]:
    result = await session.execute(
        select(PolymarketMarket).where(PolymarketMarket.match_id == match_id)
    )
    mapping: dict[str, PolymarketMarket] = {}
    for market in result.scalars():
        if not isinstance(market.outcomes_json, list):
            continue
        for outcome in market.outcomes_json:
            if isinstance(outcome, dict) and outcome.get("token_id"):
                mapping[str(outcome["token_id"])] = market
    return mapping


def _dec_str(value: Decimal | None) -> str | None:
    return str(value) if value is not None else None
