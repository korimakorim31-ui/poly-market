from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.polymarket.types import DataQuality, DiscoveredMatch, FootballMarket, MarketFamily


@dataclass(frozen=True, slots=True)
class ModelBreakdown:
    market_implied: Decimal | None
    poisson: Decimal | None
    ensemble: Decimal | None


@dataclass(frozen=True, slots=True)
class ConfidenceBreakdown:
    data_completeness: Decimal
    liquidity: Decimal | None
    spread: Decimal | None
    model_agreement: Decimal | None
    final: Decimal


@dataclass(frozen=True, slots=True)
class MatchPrediction:
    game_id: str
    match_title: str
    market: FootballMarket
    family: MarketFamily
    selection_label: str
    selected_outcome: str
    market_probability: Decimal
    model_probability: Decimal
    edge: Decimal
    confidence: Decimal
    models: ModelBreakdown
    confidence_parts: ConfidenceBreakdown
    quality: DataQuality
    created_at: datetime
    skipped_reason: str | None = None


@dataclass(frozen=True, slots=True)
class SkipDecision:
    match: DiscoveredMatch
    reason: str
