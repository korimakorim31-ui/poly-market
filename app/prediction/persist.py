from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.time import utcnow
from app.database.models import Match, Recommendation, TelegramMessage
from app.prediction.types import MatchPrediction
from app.telegram.client import SentMessage


async def get_recommendation_by_game(
    session: AsyncSession, game_id: str
) -> Recommendation | None:
    result = await session.execute(
        select(Recommendation).where(Recommendation.game_id == game_id)
    )
    return result.scalar_one_or_none()


async def list_open_recommendations(session: AsyncSession) -> list[Recommendation]:
    result = await session.execute(
        select(Recommendation).where(Recommendation.status == "published")
    )
    return list(result.scalars().all())


async def save_published_prediction(
    session: AsyncSession,
    prediction: MatchPrediction,
    sent: SentMessage,
    text: str,
) -> Recommendation:
    now = utcnow()
    match_result = await session.execute(
        select(Match).where(Match.game_id == prediction.game_id)
    )
    match = match_result.scalar_one_or_none()
    row = Recommendation(
        match_id=match.id if match else None,
        game_id=prediction.game_id,
        polymarket_market_id=prediction.market.market_id,
        family=prediction.family.value,
        selection_label=prediction.selection_label,
        selected_outcome=prediction.selected_outcome,
        line=prediction.market.line,
        model_probability=prediction.model_probability,
        market_probability=prediction.market_probability,
        edge=prediction.edge,
        confidence=prediction.confidence,
        models_json=_decimal_dict(
            {
                "market_implied": prediction.models.market_implied,
                "poisson": prediction.models.poisson,
                "ensemble": prediction.models.ensemble,
            }
        ),
        confidence_json=_decimal_dict(
            {
                "data_completeness": prediction.confidence_parts.data_completeness,
                "liquidity": prediction.confidence_parts.liquidity,
                "spread": prediction.confidence_parts.spread,
                "model_agreement": prediction.confidence_parts.model_agreement,
                "final": prediction.confidence_parts.final,
            }
        ),
        status="published",
        published_at=now,
    )
    session.add(row)
    await session.flush()
    session.add(
        TelegramMessage(
            recommendation_id=row.id,
            chat_id=sent.chat_id,
            message_id=sent.message_id,
            kind="prediction",
            text=text,
            sent_at=now,
        )
    )
    if match is not None:
        match.status = "predicted"
    return row


async def save_settlement(
    session: AsyncSession,
    recommendation: Recommendation,
    *,
    won: bool,
    edited: SentMessage | None,
    edited_text: str | None,
) -> None:
    now = utcnow()
    recommendation.status = "settled"
    recommendation.won = won
    recommendation.settled_at = now
    recommendation.settlement_source = "polymarket_resolution"
    if edited is not None and edited_text is not None:
        result = await session.execute(
            select(TelegramMessage).where(
                TelegramMessage.recommendation_id == recommendation.id,
                TelegramMessage.chat_id == edited.chat_id,
                TelegramMessage.message_id == edited.message_id,
            )
        )
        message = result.scalar_one_or_none()
        if message is not None:
            message.text = edited_text
            message.last_edited_at = now


def _decimal_dict(values: dict[str, Decimal | None]) -> dict[str, str | None]:
    return {key: str(value) if value is not None else None for key, value in values.items()}
