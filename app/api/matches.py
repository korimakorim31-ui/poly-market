from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.database.models import Match, PolymarketMarket
from app.database.session import get_session_factory

router = APIRouter()


@router.get("/matches")
async def list_matches() -> dict[str, Any]:
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(Match)
            .options(
                selectinload(Match.home_team),
                selectinload(Match.away_team),
                selectinload(Match.competition),
            )
            .order_by(Match.scheduled_end_at.asc().nullslast())
        )
        matches = result.scalars().all()
        return {"count": len(matches), "matches": [_match_brief(match) for match in matches]}


@router.get("/matches/{match_id}")
async def get_match(match_id: int) -> dict[str, Any]:
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(Match)
            .options(
                selectinload(Match.home_team),
                selectinload(Match.away_team),
                selectinload(Match.competition),
                selectinload(Match.polymarket_events),
            )
            .where(Match.id == match_id)
        )
        match = result.scalar_one_or_none()
        if match is None:
            raise HTTPException(status_code=404, detail="match not found")
        markets_result = await session.execute(
            select(PolymarketMarket).where(PolymarketMarket.match_id == match.id)
        )
        markets = markets_result.scalars().all()
        payload = _match_brief(match)
        payload["events"] = [
            {
                "id": event.polymarket_event_id,
                "slug": event.slug,
                "title": event.title,
                "role": event.event_role,
            }
            for event in match.polymarket_events
        ]
        payload["markets"] = [_market_brief(market) for market in markets]
        return payload


@router.get("/markets")
async def list_markets() -> dict[str, Any]:
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(PolymarketMarket).order_by(PolymarketMarket.id.desc())
        )
        markets = result.scalars().all()
        return {"count": len(markets), "markets": [_market_brief(market) for market in markets]}


def _match_brief(match: Match) -> dict[str, Any]:
    return {
        "id": match.id,
        "game_id": match.game_id,
        "title": match.title,
        "slug": match.slug,
        "status": match.status,
        "identity_uncertain": match.identity_uncertain,
        "scheduled_end_at": match.scheduled_end_at.isoformat() if match.scheduled_end_at else None,
        "slug_date": match.slug_date.isoformat() if match.slug_date else None,
        "home": match.home_team.name if match.home_team else None,
        "away": match.away_team.name if match.away_team else None,
        "competition": match.competition.name if match.competition else None,
    }


def _market_brief(market: PolymarketMarket) -> dict[str, Any]:
    return {
        "id": market.id,
        "polymarket_market_id": market.polymarket_market_id,
        "question": market.question,
        "family": market.family,
        "sports_market_type": market.sports_market_type,
        "line": str(market.line) if market.line is not None else None,
        "volume": str(market.volume) if market.volume is not None else None,
        "liquidity": str(market.liquidity) if market.liquidity is not None else None,
        "spread": str(market.spread) if market.spread is not None else None,
        "outcomes": market.outcomes_json,
        "data_complete": market.data_complete,
    }
