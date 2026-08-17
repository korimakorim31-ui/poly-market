from __future__ import annotations

from decimal import Decimal

from app.polymarket.types import FootballMarket, MarketFamily


def selection_label(market: FootballMarket, outcome: str) -> str:
    name = outcome.strip()
    if market.family is MarketFamily.TOTAL_GOALS and market.line is not None:
        return f"{_title(name)} { _format_line(market.line)} Goals"
    if market.family is MarketFamily.FIRST_HALF_TOTALS and market.line is not None:
        return f"{_title(name)} { _format_line(market.line)} First-Half Goals"
    if market.family is MarketFamily.SECOND_HALF_TOTALS and market.line is not None:
        return f"{_title(name)} { _format_line(market.line)} Second-Half Goals"
    if market.family is MarketFamily.TEAM_TOTALS and market.line is not None:
        team = market.group_item_title or "Team"
        return f"{team} {_title(name)} {_format_line(market.line)} Goals"
    if market.family is MarketFamily.BTTS:
        return f"BTTS { _title(name)}"
    if market.family is MarketFamily.FIRST_HALF_BTTS:
        return f"1H BTTS {_title(name)}"
    if market.family is MarketFamily.SECOND_HALF_BTTS:
        return f"2H BTTS {_title(name)}"
    return name


def _format_line(line: Decimal) -> str:
    text = format(line, "f").rstrip("0").rstrip(".")
    return text


def _title(name: str) -> str:
    if name.lower() in {"over", "under", "yes", "no"}:
        return name[:1].upper() + name[1:].lower()
    return name
