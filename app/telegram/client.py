from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.config.settings import Settings
from app.core.http import ResilientHttpClient
from app.core.logging import get_logger

logger = get_logger("telegram")


class TelegramError(RuntimeError):
    """Official Bot API returned ok=false or an unexpected payload."""


@dataclass(frozen=True, slots=True)
class SentMessage:
    chat_id: str
    message_id: int


class TelegramClient:
    """Official Telegram Bot API: https://core.telegram.org/bots/api

    Methods used:
    - getMe
    - sendMessage
    - editMessageText
    """

    def __init__(self, settings: Settings, http: ResilientHttpClient | None = None) -> None:
        if not settings.telegram_bot_token:
            raise TelegramError("TELEGRAM_BOT_TOKEN is not set")
        self.settings = settings
        # Token is only in the base URL path, as required by Telegram. Never log it.
        base = f"{settings.telegram_api_base_url.rstrip('/')}/bot{settings.telegram_bot_token}"
        self.http = http or ResilientHttpClient(
            base_url=base,
            timeout_seconds=20.0,
            requests_per_second=1.0,
            max_attempts=3,
        )

    async def aclose(self) -> None:
        await self.http.aclose()

    async def get_me(self) -> dict[str, Any]:
        payload = await self.http.get("/getMe")
        return _unwrap(payload)

    async def send_message(self, chat_id: str, text: str) -> SentMessage:
        payload = await self.http.post(
            "/sendMessage",
            json={
                "chat_id": chat_id,
                "text": text,
                "disable_web_page_preview": True,
            },
        )
        result = _unwrap(payload)
        message_id = result.get("message_id")
        raw_chat = result.get("chat")
        chat = raw_chat if isinstance(raw_chat, dict) else {}
        resolved_chat = chat.get("id", chat_id)
        if not isinstance(message_id, int):
            raise TelegramError("sendMessage did not return message_id")
        logger.info("telegram_message_sent", chat_id=str(resolved_chat), message_id=message_id)
        return SentMessage(chat_id=str(resolved_chat), message_id=message_id)

    async def edit_message_text(self, chat_id: str, message_id: int, text: str) -> SentMessage:
        payload = await self.http.post(
            "/editMessageText",
            json={
                "chat_id": chat_id,
                "message_id": message_id,
                "text": text,
                "disable_web_page_preview": True,
            },
        )
        result = _unwrap(payload)
        returned_id = result.get("message_id", message_id)
        if not isinstance(returned_id, int):
            raise TelegramError("editMessageText did not return message_id")
        logger.info("telegram_message_edited", chat_id=str(chat_id), message_id=returned_id)
        return SentMessage(chat_id=str(chat_id), message_id=returned_id)


def _unwrap(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise TelegramError("Telegram response was not a JSON object")
    if payload.get("ok") is not True:
        description = payload.get("description") or "unknown Telegram error"
        raise TelegramError(str(description))
    result = payload.get("result")
    if not isinstance(result, dict):
        raise TelegramError("Telegram result was not an object")
    return result
