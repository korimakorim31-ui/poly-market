from __future__ import annotations

from typing import Any

import pytest

from app.config.settings import Settings
from app.polymarket.discovery import FootballDiscoveryService, assemble_match
from app.polymarket.gamma import GammaClient
from app.polymarket.parse import parse_event
from app.polymarket.types import EventRole, MarketFamily
from tests.test_parse import MATCH_EVENT, MORE_MARKETS_EVENT


class FakeGamma(GammaClient):
    def __init__(self, settings: Settings, pages: dict[str, Any]) -> None:
        self.settings = settings
        self.pages = pages
        self.http = None  # type: ignore[assignment]

    async def aclose(self) -> None:
        return None

    async def resolve_soccer_tag_id(self) -> tuple[str, bool]:
        return "100350", True

    async def list_soccer_sports(self, soccer_tag_id: str) -> list[dict[str, Any]]:
        return [{"sport": "mls", "name": "MLS", "tags": f"1,100350,{soccer_tag_id}"}]

    async def iter_events(self, **kwargs: Any) -> list[dict[str, Any]]:
        if kwargs.get("game_id"):
            return self.pages["by_game"][str(kwargs["game_id"])]
        return self.pages["listed"]


@pytest.mark.asyncio
async def test_discovery_groups_one_match_and_collects_goal_markets() -> None:
    settings = Settings(
        environment="test",
        database_url="sqlite+aiosqlite:///:memory:",
        polymarket_fetch_order_books=False,
    )
    gamma = FakeGamma(
        settings,
        {
            "listed": [
                MATCH_EVENT,
                {
                    "id": "48361",
                    "slug": "ballon-dor-winner-2026",
                    "title": "Ballon d'Or Winner 2026",
                    "markets": [],
                },
                MORE_MARKETS_EVENT,
            ],
            "by_game": {
                "90104189": [MATCH_EVENT, MORE_MARKETS_EVENT],
            },
        },
    )
    service = FootballDiscoveryService(settings, gamma, clob=None)
    summary = await service.discover()
    assert summary.soccer_tag_id == "100350"
    assert summary.listed_events == 3
    assert summary.non_match_events_skipped == 1
    assert len(summary.matches) == 1
    match = summary.matches[0]
    assert match.game_id == "90104189"
    assert match.home is not None and match.home.name == "Seattle Sounders FC"
    assert match.away is not None and match.away.name == "Real Salt Lake"
    assert match.identity_uncertain is False
    families = {market.family for market in match.markets}
    assert MarketFamily.TOTAL_GOALS in families
    assert MarketFamily.BTTS in families
    assert MarketFamily.MONEYLINE in families
    roles = {event.role for event in match.events}
    assert EventRole.MAIN in roles
    assert EventRole.MORE_MARKETS in roles


def test_assemble_match_flags_uncertain_identity() -> None:
    event = parse_event(
        {
            "id": "1",
            "slug": "epl-xxx-yyy-2026-08-17",
            "title": "Unknown vs Unknown",
            "gameId": 99,
            "markets": [],
        }
    )
    assert event is not None
    match = assemble_match("99", (event,))
    assert match.identity_uncertain is True
    assert "home_team" in match.quality.missing_fields
