from __future__ import annotations

from decimal import Decimal

from app.telegram.format import format_prediction


def test_public_prediction_format() -> None:
    text = format_prediction(
        home="Manchester City",
        away="Arsenal",
        selection="Over 2.5 Goals",
        confidence=Decimal("8.9"),
    )
    assert text == (
        "⚽ Manchester City vs Arsenal\n"
        "\n"
        " Over 2.5 Goals\n"
        " Confidence: 8.9/10"
    )


def test_settled_won_keeps_original_confidence() -> None:
    text = format_prediction(
        home="Liverpool",
        away="Chelsea",
        selection="Over 2.5 Goals",
        confidence=Decimal("8.9"),
        home_score=3,
        away_score=1,
        result="won",
    )
    assert "⚽ Liverpool 3–1 Chelsea" in text
    assert "Confidence: 8.9/10" in text
    assert text.endswith("✅ WON")


def test_settled_lost_without_inventing_score() -> None:
    text = format_prediction(
        home="Arsenal",
        away="Chelsea",
        selection="Under 3.5 Goals",
        confidence=Decimal("8.9"),
        result="lost",
    )
    assert "⚽ Arsenal vs Chelsea" in text
    assert "3–2" not in text
    assert text.endswith("❌ LOST")
