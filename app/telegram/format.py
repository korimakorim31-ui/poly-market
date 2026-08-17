from __future__ import annotations

from decimal import Decimal


def format_prediction(
    *,
    home: str,
    away: str,
    selection: str,
    confidence: Decimal,
    home_score: int | None = None,
    away_score: int | None = None,
    result: str | None = None,
) -> str:
    """Public channel format. Keep it short. Do not add research text."""
    header = _header(home, away, home_score, away_score)
    lines = [
        header,
        "",
        f" {selection}",
        f" Confidence: {_confidence_text(confidence)}/10",
    ]
    if result == "won":
        lines.append("✅ WON")
    elif result == "lost":
        lines.append("❌ LOST")
    return "\n".join(lines)


def _header(
    home: str,
    away: str,
    home_score: int | None,
    away_score: int | None,
) -> str:
    if home_score is not None and away_score is not None:
        return f"⚽ {home} {home_score}–{away_score} {away}"
    return f"⚽ {home} vs {away}"


def _confidence_text(confidence: Decimal) -> str:
    return f"{confidence.quantize(Decimal('0.1'))}"
