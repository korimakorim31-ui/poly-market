from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "polymarket-football-bot"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite+aiosqlite:///./data/polymarket_football.db"
    redis_url: str = "redis://localhost:6379/0"

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_api_base_url: str = "https://api.telegram.org"
    min_confidence_to_publish: float = Field(default=6.0, ge=0.0, le=10.0)

    polymarket_api_key: str = ""
    polymarket_gamma_base_url: str = "https://gamma-api.polymarket.com"
    polymarket_clob_base_url: str = "https://clob.polymarket.com"
    polymarket_requests_per_second: float = Field(default=8.0, gt=0)
    polymarket_timeout_seconds: float = Field(default=20.0, gt=0)
    polymarket_fetch_order_books: bool = False
    polymarket_soccer_tag_slug: str = "soccer"
    polymarket_soccer_tag_id: str = "100350"
    polymarket_max_events_per_run: int | None = None

    @field_validator(
        "telegram_bot_token",
        "telegram_chat_id",
        "polymarket_api_key",
        mode="before",
    )
    @classmethod
    def empty_str_to_empty(cls, value: Any) -> Any:
        if value is None:
            return ""
        return value

    @field_validator("polymarket_max_events_per_run", mode="before")
    @classmethod
    def empty_int_to_none(cls, value: Any) -> Any:
        if value == "" or value is None:
            return None
        return value

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def is_test(self) -> bool:
        return self.environment.lower() in {"test", "testing"}

    @property
    def sync_database_url(self) -> str:
        """Alembic-friendly URL (asyncpg driver stripped)."""
        return self.database_url.replace("postgresql+asyncpg://", "postgresql://")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
