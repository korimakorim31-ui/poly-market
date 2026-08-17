from __future__ import annotations

import pytest

from app.telegram.client import TelegramError, _unwrap


def test_unwrap_send_message_result() -> None:
    result = _unwrap(
        {
            "ok": True,
            "result": {
                "message_id": 42,
                "chat": {"id": -100123, "type": "channel"},
                "text": "⚽ test",
            },
        }
    )
    assert result["message_id"] == 42


def test_unwrap_rejects_error() -> None:
    with pytest.raises(TelegramError, match="Unauthorized"):
        _unwrap({"ok": False, "description": "Unauthorized"})
