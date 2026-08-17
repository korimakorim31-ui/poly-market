from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from redis.asyncio import Redis

from app.config.settings import Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.database.session import init_schema, session_scope
from app.polymarket.clob import ClobClient
from app.polymarket.discovery import FootballDiscoveryService, summarize_goal_markets
from app.polymarket.gamma import GammaClient
from app.polymarket.persist import persist_discovery
from app.polymarket.types import DiscoverySummary

logger = get_logger("worker.polymarket")

LOCK_KEY = "lock:polymarket_discovery"
CACHE_KEY = "cache:last_discovery_summary"


async def run_discovery(
    settings: Settings | None = None,
    *,
    persist: bool = True,
    use_redis: bool = True,
) -> DiscoverySummary:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)
    redis: Redis | None = None
    lock_held = False
    if use_redis:
        redis = Redis.from_url(cfg.redis_url)
        try:
            acquired = await redis.set(LOCK_KEY, "1", nx=True, ex=600)
            if not acquired:
                raise RuntimeError("discovery already running")
            lock_held = True
        except Exception as exc:
            if isinstance(exc, RuntimeError):
                raise
            logger.warning("redis_unavailable_continuing", error=type(exc).__name__)
            redis = None

    gamma = GammaClient(cfg)
    clob = ClobClient(cfg) if cfg.polymarket_fetch_order_books else None
    try:
        service = FootballDiscoveryService(cfg, gamma, clob)
        summary = await service.discover()
        if persist:
            await init_schema(cfg)
            async with session_scope(cfg) as session:
                stored = await persist_discovery(session, summary)
            logger.info("discovery_persisted", matches=stored)
        if redis is not None:
            await redis.set(CACHE_KEY, json.dumps(_summary_preview(summary)), ex=3600)
        return summary
    finally:
        await gamma.aclose()
        if clob is not None:
            await clob.aclose()
        if redis is not None:
            if lock_held:
                await redis.delete(LOCK_KEY)
            await redis.aclose()


def _summary_preview(summary: DiscoverySummary) -> dict[str, Any]:
    return {
        "soccer_leagues": summary.soccer_leagues,
        "soccer_tag_id": summary.soccer_tag_id,
        "listed_events": summary.listed_events,
        "match_events": summary.match_events,
        "non_match_events_skipped": summary.non_match_events_skipped,
        "matches": len(summary.matches),
        "collected_at": summary.collected_at.isoformat(),
        "warnings": list(summary.warnings),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Discover Polymarket football matches")
    parser.add_argument("--no-persist", action="store_true", help="Do not write to PostgreSQL")
    parser.add_argument("--no-redis", action="store_true", help="Do not use Redis lock/cache")
    parser.add_argument("--print-json", action="store_true", help="Print a compact JSON summary")
    args = parser.parse_args()
    summary = asyncio.run(
        run_discovery(persist=not args.no_persist, use_redis=not args.no_redis)
    )
    preview = _summary_preview(summary)
    if args.print_json:
        preview["sample_goal_markets"] = [
            {
                "title": match.title,
                "game_id": match.game_id,
                "markets": summarize_goal_markets(match),
            }
            for match in summary.matches[:5]
        ]
        print(json.dumps(preview, indent=2))
    else:
        logger.info("discovery_complete", **preview)


if __name__ == "__main__":
    main()
