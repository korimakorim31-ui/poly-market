from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.config.settings import Settings
from app.core.http import ResilientHttpClient
from app.core.logging import get_logger
from app.core.time import parse_datetime, utcnow
from app.polymarket.parse import as_optional_str, parse_decimal
from app.polymarket.types import DataQuality, OrderBookLevel, OrderBookSnapshot

logger = get_logger("polymarket.clob")


class ClobClient:
    """Official CLOB read client: https://clob.polymarket.com

    Read endpoints do not require authentication.
    """

    def __init__(self, settings: Settings, http: ResilientHttpClient | None = None) -> None:
        self.settings = settings
        self.http = http or ResilientHttpClient(
            base_url=settings.polymarket_clob_base_url,
            timeout_seconds=settings.polymarket_timeout_seconds,
            requests_per_second=settings.polymarket_requests_per_second,
        )

    async def aclose(self) -> None:
        await self.http.aclose()

    async def ping(self) -> bool:
        payload = await self.http.get("/ok", accept_text=True)
        if isinstance(payload, str) and payload.strip().upper() == "OK":
            return True
        return False

    async def get_order_book(
        self, token_id: str, outcome_name: str | None = None
    ) -> OrderBookSnapshot:
        payload = await self.http.get("/book", params={"token_id": token_id})
        return parse_order_book(payload, token_id=token_id, outcome_name=outcome_name)

    async def get_price_history(
        self,
        token_id: str,
        *,
        interval: str = "1d",
        fidelity: int = 60,
    ) -> list[dict[str, Any]] | None:
        payload = await self.http.get(
            "/prices-history",
            params={"market": token_id, "interval": interval, "fidelity": fidelity},
        )
        if isinstance(payload, dict) and isinstance(payload.get("history"), list):
            history = payload["history"]
            return [item for item in history if isinstance(item, dict)]
        return None


def parse_order_book(
    payload: object,
    *,
    token_id: str,
    outcome_name: str | None = None,
) -> OrderBookSnapshot:
    missing: list[str] = []
    if not isinstance(payload, dict):
        return OrderBookSnapshot(
            token_id=token_id,
            outcome_name=outcome_name,
            condition_id=None,
            collected_at=utcnow(),
            bids=(),
            asks=(),
            best_bid=None,
            best_ask=None,
            spread=None,
            bid_depth=None,
            ask_depth=None,
            last_trade_price=None,
            tick_size=None,
            min_order_size=None,
            book_hash=None,
            quality=DataQuality(complete=False, missing_fields=("order_book",)),
        )

    bids = _parse_levels(payload.get("bids"))
    asks = _parse_levels(payload.get("asks"))
    if payload.get("bids") is None:
        missing.append("bids")
    if payload.get("asks") is None:
        missing.append("asks")

    # Official docs: bids ascending, asks descending; best is the last entry.
    best_bid = bids[-1].price if bids else None
    best_ask = asks[-1].price if asks else None
    spread: Decimal | None = None
    if best_bid is not None and best_ask is not None:
        spread = best_ask - best_bid

    collected = parse_datetime(payload.get("timestamp")) or utcnow()
    condition_id = as_optional_str(payload.get("market") or payload.get("conditionId"))
    actual_token = as_optional_str(payload.get("asset_id") or payload.get("tokenId")) or token_id

    return OrderBookSnapshot(
        token_id=actual_token,
        outcome_name=outcome_name,
        condition_id=condition_id,
        collected_at=collected,
        bids=bids,
        asks=asks,
        best_bid=best_bid,
        best_ask=best_ask,
        spread=spread,
        bid_depth=sum((level.size for level in bids), start=Decimal("0")) if bids else None,
        ask_depth=sum((level.size for level in asks), start=Decimal("0")) if asks else None,
        last_trade_price=parse_decimal(
            payload.get("last_trade_price") or payload.get("lastTradePrice")
        ),
        tick_size=parse_decimal(payload.get("tick_size") or payload.get("tickSize")),
        min_order_size=parse_decimal(payload.get("min_order_size") or payload.get("minOrderSize")),
        book_hash=as_optional_str(payload.get("hash")),
        quality=DataQuality(complete=not missing, missing_fields=tuple(missing)),
    )


def _parse_levels(value: object) -> tuple[OrderBookLevel, ...]:
    if not isinstance(value, list):
        return ()
    levels: list[OrderBookLevel] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        price = parse_decimal(item.get("price"))
        size = parse_decimal(item.get("size"))
        if price is None or size is None:
            continue
        levels.append(OrderBookLevel(price=price, size=size))
    return tuple(levels)
