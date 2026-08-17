from __future__ import annotations

import argparse
import asyncio
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config.settings import Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.database.models import Match, Recommendation
from app.database.session import init_schema, session_scope
from app.polymarket.gamma import GammaClient
from app.polymarket.parse import parse_market
from app.prediction.persist import (
    get_recommendation_by_game,
    save_published_prediction,
    save_settlement,
)
from app.prediction.select import decide_prediction
from app.prediction.settle import settlement_from_market
from app.prediction.types import SkipDecision
from app.telegram.client import TelegramClient, TelegramError
from app.telegram.format import format_prediction
from app.workers.polymarket_worker import run_discovery

logger = get_logger("worker.pipeline")


async def publish_predictions(settings: Settings) -> dict[str, int]:
    if not settings.telegram_configured:
        logger.warning("telegram_not_configured")
        return {"published": 0, "skipped": 0, "already": 0}

    summary = await run_discovery(settings, persist=True, use_redis=False)
    telegram = TelegramClient(settings)
    counts = {"published": 0, "skipped": 0, "already": 0}
    try:
        async with session_scope(settings) as session:
            for match in summary.matches:
                existing = await get_recommendation_by_game(session, match.game_id)
                if existing is not None:
                    counts["already"] += 1
                    continue
                decision = decide_prediction(match)
                if isinstance(decision, SkipDecision):
                    logger.info(
                        "prediction_skipped",
                        game_id=match.game_id,
                        reason=decision.reason,
                    )
                    counts["skipped"] += 1
                    continue
                if decision.confidence < Decimal(str(settings.min_confidence_to_publish)):
                    logger.info(
                        "prediction_below_confidence",
                        game_id=match.game_id,
                        confidence=str(decision.confidence),
                    )
                    counts["skipped"] += 1
                    continue
                if match.home is None or match.away is None:
                    counts["skipped"] += 1
                    continue
                text = format_prediction(
                    home=match.home.name,
                    away=match.away.name,
                    selection=decision.selection_label,
                    confidence=decision.confidence,
                )
                sent = await telegram.send_message(settings.telegram_chat_id, text)
                await save_published_prediction(session, decision, sent, text)
                counts["published"] += 1
                logger.info(
                    "prediction_published",
                    game_id=match.game_id,
                    selection=decision.selection_label,
                    confidence=str(decision.confidence),
                    message_id=sent.message_id,
                )
    finally:
        await telegram.aclose()
    return counts


async def settle_predictions(settings: Settings) -> dict[str, int]:
    await init_schema(settings)
    gamma = GammaClient(settings)
    telegram = TelegramClient(settings) if settings.telegram_configured else None
    counts = {"settled": 0, "pending": 0, "errors": 0}
    try:
        async with session_scope(settings) as session:
            result = await session.execute(
                select(Recommendation)
                .options(
                    selectinload(Recommendation.telegram_messages),
                    selectinload(Recommendation.match).selectinload(Match.home_team),
                    selectinload(Recommendation.match).selectinload(Match.away_team),
                )
                .where(Recommendation.status == "published")
            )
            open_rows = list(result.scalars().all())
            for row in open_rows:
                try:
                    payload = await gamma.get_market_by_id(row.polymarket_market_id)
                except Exception:
                    counts["errors"] += 1
                    logger.warning(
                        "settlement_fetch_failed",
                        market_id=row.polymarket_market_id,
                    )
                    continue
                market = parse_market(payload, event_id="")
                if market is None:
                    counts["errors"] += 1
                    continue
                won = settlement_from_market(market, row.selected_outcome)
                if won is None:
                    counts["pending"] += 1
                    continue
                home, away = _team_names(row)
                edited = None
                edited_text = format_prediction(
                    home=home,
                    away=away,
                    selection=row.selection_label,
                    confidence=row.confidence,
                    result="won" if won else "lost",
                )
                message = row.telegram_messages[0] if row.telegram_messages else None
                if telegram is not None and message is not None:
                    try:
                        edited = await telegram.edit_message_text(
                            message.chat_id,
                            message.message_id,
                            edited_text,
                        )
                    except TelegramError as exc:
                        if "message is not modified" not in str(exc).lower():
                            logger.warning(
                                "telegram_edit_failed",
                                message_id=message.message_id,
                                error=str(exc),
                            )
                await save_settlement(
                    session,
                    row,
                    won=won,
                    edited=edited,
                    edited_text=edited_text,
                )
                counts["settled"] += 1
    finally:
        await gamma.aclose()
        if telegram is not None:
            await telegram.aclose()
    return counts


def _team_names(row: Recommendation) -> tuple[str, str]:
    match = row.match
    if match is not None and match.home_team is not None and match.away_team is not None:
        return match.home_team.name, match.away_team.name
    return "Home", "Away"


def main() -> None:
    parser = argparse.ArgumentParser(description="Free Polymarket + Telegram pipeline")
    parser.add_argument("--publish", action="store_true", help="Discover and send new predictions")
    parser.add_argument("--settle", action="store_true", help="Settle published predictions")
    parser.add_argument("--once", action="store_true", help="Publish then settle")
    args = parser.parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)
    if not (args.publish or args.settle or args.once):
        args.once = True

    async def _run() -> None:
        if args.publish or args.once:
            published = await publish_predictions(settings)
            logger.info("publish_complete", **published)
        if args.settle or args.once:
            settled = await settle_predictions(settings)
            logger.info("settle_complete", **settled)

    asyncio.run(_run())


if __name__ == "__main__":
    main()
