from __future__ import annotations

from app.polymarket.parse import is_soccer_sport


def test_soccer_tag_filters_leagues() -> None:
    epl = {
        "sport": "epl",
        "name": "Premier League",
        "tags": "1,82,306,100639,100350",
    }
    nfl = {
        "sport": "nfl",
        "name": "NFL",
        "tags": "1,100639,1186",
    }
    assert is_soccer_sport(epl, "100350") is True
    assert is_soccer_sport(nfl, "100350") is False
    assert is_soccer_sport({"sport": "broken"}, "100350") is False
