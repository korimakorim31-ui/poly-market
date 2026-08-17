from __future__ import annotations

import pytest
from sqlalchemy import select

from app.config.settings import Settings
from app.core.time import utcnow
from app.database.models import Match, PolymarketMarket, PolymarketPrice
from app.database.session import dispose_engine, init_schema, session_scope
from app.polymarket.discovery import assemble_match
from app.polymarket.parse import parse_event
from app.polymarket.persist import persist_discovery
from app.polymarket.types import DiscoverySummary
from tests.test_parse import MATCH_EVENT, MORE_MARKETS_EVENT


@pytest.mark.asyncio
async def test_persist_match_and_append_only_prices(tmp_path) -> None:
    db_path = tmp_path / "test.db"
    settings = Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
    )
    await dispose_engine()
    await init_schema(settings)
    main = parse_event(MATCH_EVENT)
    more = parse_event(MORE_MARKETS_EVENT)
    assert main and more
    discovered = assemble_match("90104189", (main, more))
    summary = DiscoverySummary(
        soccer_leagues=1,
        soccer_tag_id="100350",
        listed_events=2,
        match_events=2,
        non_match_events_skipped=0,
        matches=(discovered,),
        collected_at=utcnow(),
    )
    async with session_scope(settings) as session:
        stored = await persist_discovery(session, summary)
        assert stored == 1
    async with session_scope(settings) as session:
        stored = await persist_discovery(session, summary)
        assert stored == 1
        matches = (await session.execute(select(Match))).scalars().all()
        markets = (await session.execute(select(PolymarketMarket))).scalars().all()
        prices = (await session.execute(select(PolymarketPrice))).scalars().all()
        assert len(matches) == 1
        assert matches[0].title == "Seattle Sounders FC vs Real Salt Lake"
        assert len(markets) == 3
        assert len(prices) == 6  # two snapshots, append-only
    await dispose_engine()
