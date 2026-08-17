from __future__ import annotations

from decimal import Decimal

from app.polymarket.parse import (
    event_role_from_slug,
    extract_event_list,
    parse_event,
    parse_json_list,
    parse_market,
    parse_slug_parts,
)
from app.polymarket.types import EventRole, MarketFamily

MATCH_EVENT = {
    "id": "276538",
    "slug": "mls-sea-rsl-2026-04-12",
    "title": "Seattle Sounders FC vs. Real Salt Lake",
    "gameId": 90104189,
    "active": True,
    "closed": False,
    "volume": 3389.217959,
    "liquidity": 3512.68363,
    "startDate": "2026-03-16T16:13:20.4962Z",
    "endDate": "2026-09-24T01:30:00Z",
    "sport": {
        "id": 33,
        "sport": "mls",
        "name": "MLS",
        "tags": "1,100639,100350,100100",
        "primaryTagId": 100100,
        "series": "10189",
    },
    "teams": [
        {
            "id": 115071,
            "name": "Seattle Sounders FC",
            "league": "mls",
            "abbreviation": "sea",
            "ordering": "home",
        },
        {
            "id": 115069,
            "name": "Real Salt Lake",
            "league": "mls",
            "abbreviation": "rsl",
            "ordering": "away",
        },
    ],
    "markets": [
        {
            "id": "1607632",
            "question": "Will Seattle Sounders FC win on 2026-04-12?",
            "slug": "mls-sea-rsl-2026-04-12-sea",
            "conditionId": "0xabc",
            "sportsMarketType": "moneyline",
            "groupItemTitle": "Seattle Sounders FC",
            "outcomes": '["Yes", "No"]',
            "outcomePrices": '["0.39", "0.61"]',
            "clobTokenIds": '["111", "222"]',
            "volume": "1440.96",
            "liquidity": "1611.26",
            "spread": 0.2,
            "bestBid": 0.29,
            "bestAsk": 0.49,
            "lastTradePrice": 0.39,
            "active": True,
            "closed": False,
            "acceptingOrders": True,
        }
    ],
}

MORE_MARKETS_EVENT = {
    "id": "276707",
    "slug": "mls-sea-rsl-2026-04-12-more-markets",
    "title": "Seattle Sounders FC vs. Real Salt Lake - More Markets",
    "gameId": 90104189,
    "active": True,
    "closed": False,
    "sport": MATCH_EVENT["sport"],
    "teams": MATCH_EVENT["teams"],
    "markets": [
        {
            "id": "1608635",
            "question": "Seattle Sounders FC vs. Real Salt Lake: O/U 2.5",
            "sportsMarketType": "totals",
            "line": 2.5,
            "groupItemTitle": "O/U 2.5",
            "outcomes": '["Over", "Under"]',
            "outcomePrices": '["0.62", "0.38"]',
            "clobTokenIds": '["333", "444"]',
            "volume": "2.51",
            "liquidity": "1356.24",
            "spread": 0.04,
            "active": True,
            "closed": False,
        },
        {
            "id": "1608638",
            "question": "Seattle Sounders FC vs. Real Salt Lake: Both Teams to Score",
            "sportsMarketType": "both_teams_to_score",
            "groupItemTitle": "Both Teams to Score",
            "outcomes": '["Yes", "No"]',
            "outcomePrices": '["0.595", "0.405"]',
            "clobTokenIds": '["555", "666"]',
            "liquidity": "1532.35",
        },
    ],
}


def test_parse_json_list_accepts_encoded_and_native() -> None:
    assert parse_json_list('["Over", "Under"]') == ["Over", "Under"]
    assert parse_json_list(["Yes", "No"]) == ["Yes", "No"]
    assert parse_json_list("not-json") is None
    assert parse_json_list(None) is None


def test_parse_slug_parts_and_roles() -> None:
    parts = parse_slug_parts("mls-sea-rsl-2026-04-12-more-markets")
    assert parts.matched is True
    assert parts.league == "mls"
    assert parts.home_abbr == "sea"
    assert parts.away_abbr == "rsl"
    assert parts.slug_date.isoformat() == "2026-04-12"
    assert event_role_from_slug("mls-sea-rsl-2026-04-12") is EventRole.MAIN
    assert event_role_from_slug("mls-sea-rsl-2026-04-12-more-markets") is EventRole.MORE_MARKETS
    assert event_role_from_slug("ballon-dor-winner-2026") is EventRole.UNKNOWN


def test_parse_match_event() -> None:
    event = parse_event(MATCH_EVENT)
    assert event is not None
    assert event.game_id == "90104189"
    assert event.sport is not None
    assert event.sport.sport_code == "mls"
    assert event.teams[0].ordering == "home"
    assert event.markets[0].family is MarketFamily.MONEYLINE
    assert event.markets[0].outcomes[0].price == Decimal("0.39")
    assert event.quality.complete is True


def test_parse_more_markets_goal_lines() -> None:
    event = parse_event(MORE_MARKETS_EVENT)
    assert event is not None
    families = {market.family for market in event.markets}
    assert MarketFamily.TOTAL_GOALS in families
    assert MarketFamily.BTTS in families
    totals = next(m for m in event.markets if m.family is MarketFamily.TOTAL_GOALS)
    assert totals.line == Decimal("2.5")
    assert totals.outcomes[0].name == "Over"
    assert totals.outcomes[0].price == Decimal("0.62")


def test_missing_prices_are_not_invented() -> None:
    market = parse_market(
        {
            "id": "1",
            "question": "O/U 2.5",
            "sportsMarketType": "totals",
            "line": 2.5,
            "outcomes": '["Over", "Under"]',
        },
        event_id="e1",
    )
    assert market is not None
    assert market.outcomes[0].price is None
    assert market.outcomes[1].price is None
    assert market.quality.complete is False
    assert "outcomePrices[0]" in market.quality.missing_fields


def test_extract_event_list_from_keyset_and_offset() -> None:
    offset_events, cursor = extract_event_list([{"id": "1", "title": "A"}])
    assert len(offset_events) == 1
    assert cursor is None
    keyset_events, next_cursor = extract_event_list(
        {"events": [{"id": "2", "title": "B"}], "next_cursor": "abc"}
    )
    assert keyset_events[0]["id"] == "2"
    assert next_cursor == "abc"


def test_non_match_payload_is_flagged() -> None:
    event = parse_event(
        {
            "id": "48361",
            "slug": "ballon-dor-winner-2026",
            "title": "Ballon d'Or Winner 2026",
            "markets": [],
        }
    )
    assert event is not None
    assert event.game_id is None
    assert event.quality.complete is False
    assert "gameId" in event.quality.missing_fields
