from __future__ import annotations

from app.polymarket.discovery import assemble_match
from app.polymarket.parse import parse_event
from app.prediction.select import decide_prediction
from app.prediction.types import MatchPrediction, SkipDecision
from tests.test_parse import MATCH_EVENT, MORE_MARKETS_EVENT


def test_one_goal_prediction_per_match() -> None:
    main = parse_event(MATCH_EVENT)
    more = parse_event(MORE_MARKETS_EVENT)
    assert main and more
    match = assemble_match("90104189", (main, more))
    decision = decide_prediction(match)
    assert isinstance(decision, MatchPrediction)
    assert decision.selection_label
    assert 0 < decision.confidence <= 10
    assert decision.market_probability is not None


def test_skips_uncertain_identity() -> None:
    event = parse_event(
        {
            "id": "1",
            "slug": "epl-xxx-yyy-2026-08-17",
            "title": "Unknown vs Unknown",
            "gameId": 99,
            "markets": [
                {
                    "id": "2",
                    "question": "O/U 2.5",
                    "sportsMarketType": "totals",
                    "line": 2.5,
                    "outcomes": '["Over", "Under"]',
                    "outcomePrices": '["0.62", "0.38"]',
                    "liquidity": "1000",
                    "volume": "50",
                }
            ],
        }
    )
    assert event is not None
    match = assemble_match("99", (event,))
    decision = decide_prediction(match)
    assert isinstance(decision, SkipDecision)
    assert decision.reason == "match_identity_uncertain"
