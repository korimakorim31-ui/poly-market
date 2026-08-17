from __future__ import annotations

from decimal import Decimal

from app.polymarket.types import FootballMarket


def settlement_from_market(
    market: FootballMarket, selected_outcome: str
) -> bool | None:
    """Return True/False if the market is resolved, else None.

    Uses Polymarket outcome prices only. A resolved binary market has one
    outcome near 1 and the other near 0. Scores are not invented.
    """
    if not market.outcomes:
        return None
    selected = None
    others: list[Decimal] = []
    for outcome in market.outcomes:
        if outcome.price is None:
            continue
        if outcome.name.lower() == selected_outcome.lower():
            selected = outcome.price
        else:
            others.append(outcome.price)

    if selected is None:
        return None

    if market.closed or _is_resolved(selected, others):
        return selected >= Decimal("0.95")
    return None


def _is_resolved(selected: Decimal, others: list[Decimal]) -> bool:
    if selected >= Decimal("0.95") or selected <= Decimal("0.05"):
        if not others:
            return selected >= Decimal("0.99") or selected <= Decimal("0.01")
        return any(price >= Decimal("0.95") or price <= Decimal("0.05") for price in others)
    return False
