from __future__ import annotations

from decimal import Decimal

from app.core.time import utcnow
from app.polymarket.classify import classify_market, implied_probability, inspect_market_quality
from app.polymarket.clob import parse_order_book
from app.polymarket.types import FootballMarket, MarketFamily, OutcomeQuote


def _quotes(*pairs: tuple[str, str | None]) -> tuple[OutcomeQuote, ...]:
    return tuple(
        OutcomeQuote(name=name, token_id=None, price=Decimal(price) if price else None)
        for name, price in pairs
    )


def test_official_sports_market_types() -> None:
    assert (
        classify_market(
            sports_market_type="totals",
            question="Team A vs Team B: O/U 2.5",
            group_item_title="O/U 2.5",
            line=Decimal("2.5"),
            outcomes=_quotes(("Over", "0.62"), ("Under", "0.38")),
        )
        is MarketFamily.TOTAL_GOALS
    )
    assert (
        classify_market(
            sports_market_type="both_teams_to_score",
            question="Both Teams to Score",
            group_item_title=None,
            line=None,
            outcomes=_quotes(("Yes", "0.59"), ("No", "0.41")),
        )
        is MarketFamily.BTTS
    )
    assert (
        classify_market(
            sports_market_type="soccer_team_totals",
            question="Seattle Sounders FC team total 1.5",
            group_item_title=None,
            line=Decimal("1.5"),
            outcomes=_quotes(("Over", "0.5"), ("Under", "0.5")),
        )
        is MarketFamily.TEAM_TOTALS
    )
    assert (
        classify_market(
            sports_market_type="first_half_totals",
            question="First half O/U 0.5",
            group_item_title=None,
            line=Decimal("0.5"),
            outcomes=_quotes(("Over", "0.7"), ("Under", "0.3")),
        )
        is MarketFamily.FIRST_HALF_TOTALS
    )


def test_unknown_official_type_is_other_not_invented() -> None:
    family = classify_market(
        sports_market_type="player_shots_on_target",
        question="Will X have 2+ shots on target?",
        group_item_title=None,
        line=None,
        outcomes=_quotes(("Yes", "0.2"), ("No", "0.8")),
    )
    assert family is MarketFamily.OTHER


def test_question_fallback_when_type_missing() -> None:
    family = classify_market(
        sports_market_type=None,
        question="Arsenal vs Chelsea: O/U 3.5",
        group_item_title="O/U 3.5",
        line=None,
        outcomes=_quotes(("Over", "0.4"), ("Under", "0.6")),
    )
    assert family is MarketFamily.TOTAL_GOALS
    quality = inspect_market_quality(
        family=family,
        sports_market_type=None,
        line=None,
        outcomes=_quotes(("Over", "0.4"), ("Under", "0.6")),
    )
    assert quality.complete is False
    assert "line" in quality.missing_fields


def test_implied_probability_and_order_book_best_prices() -> None:
    market = FootballMarket(
        market_id="1",
        event_id="e",
        question="O/U 2.5",
        slug=None,
        condition_id=None,
        sports_market_type="totals",
        family=MarketFamily.TOTAL_GOALS,
        line=Decimal("2.5"),
        group_item_title="O/U 2.5",
        outcomes=_quotes(("Over", "0.62"), ("Under", "0.38")),
        volume=None,
        liquidity=None,
        spread=None,
        best_bid=None,
        best_ask=None,
        last_trade_price=None,
        accepting_orders=None,
        active=True,
        closed=False,
        fetched_at=utcnow(),
        quality=inspect_market_quality(
            family=MarketFamily.TOTAL_GOALS,
            sports_market_type="totals",
            line=Decimal("2.5"),
            outcomes=_quotes(("Over", "0.62"), ("Under", "0.38")),
        ),
    )
    assert implied_probability(market, "Over") == Decimal("0.62")
    assert implied_probability(market, "Yes") is None

    book = parse_order_book(
        {
            "market": "0xabc",
            "asset_id": "333",
            "timestamp": "1782753357257",
            "hash": "deadbeef",
            "bids": [
                {"price": "0.01", "size": "100"},
                {"price": "0.60", "size": "25"},
            ],
            "asks": [
                {"price": "0.99", "size": "80"},
                {"price": "0.64", "size": "10"},
            ],
            "min_order_size": "5",
            "tick_size": "0.01",
            "last_trade_price": "0.62",
        },
        token_id="333",
        outcome_name="Over",
    )
    assert book.best_bid == Decimal("0.60")
    assert book.best_ask == Decimal("0.64")
    assert book.spread == Decimal("0.04")
    assert book.quality.complete is True


def test_empty_order_book_is_not_fabricated() -> None:
    book = parse_order_book(None, token_id="missing")
    assert book.best_bid is None
    assert book.bids == ()
    assert book.quality.complete is False
