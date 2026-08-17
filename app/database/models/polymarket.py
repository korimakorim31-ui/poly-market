from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.models.base import Base


class PolymarketEvent(Base):
    __tablename__ = "polymarket_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    polymarket_event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    match_id: Mapped[int | None] = mapped_column(
        ForeignKey("matches.id"), nullable=True, index=True
    )
    slug: Mapped[str | None] = mapped_column(String(512), nullable=True)
    title: Mapped[str] = mapped_column(String(512))
    event_role: Mapped[str] = mapped_column(String(64), default="unknown")
    game_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    active: Mapped[bool | None] = mapped_column(nullable=True)
    closed: Mapped[bool | None] = mapped_column(nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    liquidity: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    match: Mapped[Any] = relationship("Match", back_populates="polymarket_events")
    markets: Mapped[list[PolymarketMarket]] = relationship(back_populates="event")


class PolymarketMarket(Base):
    __tablename__ = "polymarket_markets"

    id: Mapped[int] = mapped_column(primary_key=True)
    polymarket_market_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    event_id: Mapped[int | None] = mapped_column(
        ForeignKey("polymarket_events.id"), nullable=True, index=True
    )
    match_id: Mapped[int | None] = mapped_column(
        ForeignKey("matches.id"), nullable=True, index=True
    )
    condition_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    slug: Mapped[str | None] = mapped_column(String(512), nullable=True)
    question: Mapped[str] = mapped_column(Text)
    sports_market_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    family: Mapped[str] = mapped_column(String(64))
    line: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    group_item_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    outcomes_json: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(JSON, nullable=True)
    accepting_orders: Mapped[bool | None] = mapped_column(nullable=True)
    active: Mapped[bool | None] = mapped_column(nullable=True)
    closed: Mapped[bool | None] = mapped_column(nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    liquidity: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    spread: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    data_complete: Mapped[bool] = mapped_column(default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    event: Mapped[PolymarketEvent | None] = relationship(back_populates="markets")
    prices: Mapped[list[PolymarketPrice]] = relationship(back_populates="market")
    orderbooks: Mapped[list[PolymarketOrderBook]] = relationship(back_populates="market")


class PolymarketPrice(Base):
    __tablename__ = "polymarket_prices"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("polymarket_markets.id"), index=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    source: Mapped[str] = mapped_column(String(32), default="gamma")
    best_bid: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    best_ask: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    last_trade_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    spread: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    liquidity: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    outcome_prices_json: Mapped[dict[str, Any] | list[Any] | None] = mapped_column(
        JSON, nullable=True
    )

    market: Mapped[PolymarketMarket] = relationship(back_populates="prices")


class PolymarketOrderBook(Base):
    __tablename__ = "polymarket_orderbooks"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_id: Mapped[int] = mapped_column(ForeignKey("polymarket_markets.id"), index=True)
    token_id: Mapped[str] = mapped_column(String(128), index=True)
    outcome_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    condition_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    best_bid: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    best_ask: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    spread: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    bid_depth: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    ask_depth: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    last_trade_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    tick_size: Mapped[Decimal | None] = mapped_column(Numeric(12, 6), nullable=True)
    min_order_size: Mapped[Decimal | None] = mapped_column(Numeric(20, 8), nullable=True)
    book_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    bids_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    asks_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)

    market: Mapped[PolymarketMarket] = relationship(back_populates="orderbooks")
