from __future__ import annotations

import os

import pytest

from app.config.settings import Settings
from app.polymarket.gamma import GammaClient
from app.polymarket.parse import is_soccer_sport, parse_event

pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_POLYMARKET") != "1",
    reason="set RUN_LIVE_POLYMARKET=1 to hit the official Gamma API",
)
@pytest.mark.asyncio
async def test_live_soccer_tag_and_one_match_event() -> None:
    settings = Settings(environment="test", polymarket_max_events_per_run=20)
    client = GammaClient(settings)
    try:
        tag_id, resolved = await client.resolve_soccer_tag_id()
        assert resolved is True
        assert tag_id == "100350"
        sports = await client.list_soccer_sports(tag_id)
        assert any(is_soccer_sport(item, tag_id) for item in sports)
        events = await client.iter_events(tag_id=tag_id, page_size=20, max_events=20)
        parsed = [parse_event(item) for item in events]
        assert any(event is not None for event in parsed)
    finally:
        await client.aclose()
