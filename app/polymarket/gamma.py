from __future__ import annotations

from typing import Any

from app.config.settings import Settings
from app.core.http import ResilientHttpClient
from app.core.logging import get_logger
from app.polymarket.parse import as_optional_str, extract_event_list, is_soccer_sport
from app.polymarket.types import VERIFIED_SOCCER_TAG_ID

logger = get_logger("polymarket.gamma")


class GammaClient:
    """Official Gamma API client: https://gamma-api.polymarket.com"""

    def __init__(self, settings: Settings, http: ResilientHttpClient | None = None) -> None:
        self.settings = settings
        self.http = http or ResilientHttpClient(
            base_url=settings.polymarket_gamma_base_url,
            timeout_seconds=settings.polymarket_timeout_seconds,
            requests_per_second=settings.polymarket_requests_per_second,
        )

    async def aclose(self) -> None:
        await self.http.aclose()

    async def list_sports(self) -> list[dict[str, Any]]:
        payload = await self.http.get("/sports")
        if not isinstance(payload, list):
            logger.warning("sports_payload_unexpected", payload_type=type(payload).__name__)
            return []
        return [item for item in payload if isinstance(item, dict)]

    async def get_tag_by_slug(self, slug: str) -> dict[str, Any] | None:
        payload = await self.http.get(f"/tags/slug/{slug}")
        if isinstance(payload, dict) and payload.get("id") is not None:
            return payload
        return None

    async def resolve_soccer_tag_id(self) -> tuple[str, bool]:
        """Return (tag_id, resolved_from_live_api)."""
        try:
            tag = await self.get_tag_by_slug(self.settings.polymarket_soccer_tag_slug)
        except Exception:
            logger.warning("soccer_tag_lookup_failed")
            tag = None
        if tag is not None:
            tag_id = as_optional_str(tag.get("id"))
            if tag_id:
                return tag_id, True
        fallback = self.settings.polymarket_soccer_tag_id or VERIFIED_SOCCER_TAG_ID
        logger.warning("using_configured_soccer_tag_fallback", tag_id=fallback)
        return fallback, False

    async def list_soccer_sports(self, soccer_tag_id: str) -> list[dict[str, Any]]:
        sports = await self.list_sports()
        return [item for item in sports if is_soccer_sport(item, soccer_tag_id)]

    async def list_events_page(
        self,
        *,
        tag_id: str | None = None,
        game_id: str | None = None,
        closed: bool = False,
        active: bool | None = True,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "closed": str(closed).lower(),
            "limit": limit,
            "offset": offset,
        }
        if active is not None:
            params["active"] = str(active).lower()
        if tag_id is not None:
            params["tag_id"] = tag_id
        if game_id is not None:
            params["game_id"] = game_id
        payload = await self.http.get("/events", params=params)
        events, _ = extract_event_list(payload)
        return events

    async def iter_events(
        self,
        *,
        tag_id: str | None = None,
        game_id: str | None = None,
        closed: bool = False,
        active: bool | None = True,
        page_size: int = 100,
        max_events: int | None = None,
    ) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        offset = 0
        while True:
            remaining = None if max_events is None else max_events - len(collected)
            if remaining is not None and remaining <= 0:
                break
            limit = page_size if remaining is None else min(page_size, remaining)
            page = await self.list_events_page(
                tag_id=tag_id,
                game_id=game_id,
                closed=closed,
                active=active,
                limit=limit,
                offset=offset,
            )
            if not page:
                break
            collected.extend(page)
            if len(page) < limit:
                break
            offset += len(page)
        return collected

    async def get_event_by_id(self, event_id: str) -> dict[str, Any] | None:
        payload = await self.http.get(f"/events/{event_id}")
        return payload if isinstance(payload, dict) else None

    async def get_event_by_slug(self, slug: str) -> dict[str, Any] | None:
        payload = await self.http.get(f"/events/slug/{slug}")
        return payload if isinstance(payload, dict) else None

    async def list_events_for_game(self, game_id: str) -> list[dict[str, Any]]:
        return await self.iter_events(game_id=game_id, active=None, closed=False, page_size=50)

    async def get_market_by_id(self, market_id: str) -> dict[str, Any] | None:
        payload = await self.http.get(f"/markets/{market_id}")
        return payload if isinstance(payload, dict) else None
