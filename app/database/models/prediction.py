from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (UniqueConstraint("game_id", name="uq_recommendations_game_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int | None] = mapped_column(ForeignKey("matches.id"), nullable=True)
    game_id: Mapped[str] = mapped_column(String(64), index=True)
    polymarket_market_id: Mapped[str] = mapped_column(String(64), index=True)
    family: Mapped[str] = mapped_column(String(64))
    selection_label: Mapped[str] = mapped_column(String(255))
    selected_outcome: Mapped[str] = mapped_column(String(64))
    line: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    model_probability: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    market_probability: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    edge: Mapped[Decimal] = mapped_column(Numeric(12, 6))
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    models_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    confidence_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="published")
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    won: Mapped[bool | None] = mapped_column(nullable=True)
    home_score: Mapped[int | None] = mapped_column(nullable=True)
    away_score: Mapped[int | None] = mapped_column(nullable=True)
    settlement_source: Mapped[str | None] = mapped_column(String(64), nullable=True)

    match: Mapped[Any] = relationship("Match")
    telegram_messages: Mapped[list[TelegramMessage]] = relationship(
        back_populates="recommendation"
    )


class TelegramMessage(Base):
    __tablename__ = "telegram_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    recommendation_id: Mapped[int] = mapped_column(
        ForeignKey("recommendations.id"), index=True
    )
    chat_id: Mapped[str] = mapped_column(String(64))
    message_id: Mapped[int] = mapped_column()
    kind: Mapped[str] = mapped_column(String(32), default="prediction")
    text: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_edited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    recommendation: Mapped[Recommendation] = relationship(back_populates="telegram_messages")
