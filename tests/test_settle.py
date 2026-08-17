from __future__ import annotations

from app.polymarket.parse import parse_market
from app.prediction.settle import settlement_from_market


def test_resolved_over_wins() -> None:
    market = parse_market(
        {
            "id": "1",
            "question": "O/U 2.5",
            "sportsMarketType": "totals",
            "line": 2.5,
            "outcomes": '["Over", "Under"]',
            "outcomePrices": '["1", "0"]',
            "closed": True,
        },
        event_id="e",
    )
    assert market is not None
    assert settlement_from_market(market, "Over") is True
    assert settlement_from_market(market, "Under") is False


def test_open_market_is_not_settled() -> None:
    market = parse_market(
        {
            "id": "1",
            "question": "O/U 2.5",
            "sportsMarketType": "totals",
            "line": 2.5,
            "outcomes": '["Over", "Under"]',
            "outcomePrices": '["0.62", "0.38"]',
            "closed": False,
        },
        event_id="e",
    )
    assert market is not None
    assert settlement_from_market(market, "Over") is None
