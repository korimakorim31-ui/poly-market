from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter
from redis.asyncio import Redis
from sqlalchemy import text

from app.config.settings import get_settings
from app.core.http import ResilientHttpClient
from app.database.session import get_session_factory
from app.telegram.client import TelegramClient, TelegramError

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "environment": settings.environment,
        "checks": {
            "database": await _check_database(),
            "redis": await _check_redis(settings.redis_url),
            "polymarket": await _check_polymarket(
                settings.polymarket_gamma_base_url,
                settings.polymarket_clob_base_url,
            ),
            "football_providers": {
                "status": "disabled",
                "detail": "Free mode: no paid football web API is configured",
            },
            "telegram": await _check_telegram(),
            "workers": {
                "status": "pending",
                "detail": "Worker supervision lands in a later phase",
            },
        },
    }


async def _check_database() -> dict[str, Any]:
    started = time.perf_counter()
    try:
        factory = get_session_factory()
        async with factory() as session:
            await session.execute(text("SELECT 1"))
        return {"status": "ok", "latency_ms": _ms(started)}
    except Exception as exc:
        return {"status": "down", "latency_ms": _ms(started), "error": type(exc).__name__}


async def _check_redis(url: str) -> dict[str, Any]:
    started = time.perf_counter()
    client = Redis.from_url(url, socket_connect_timeout=2)
    try:
        await client.ping()
        return {"status": "ok", "latency_ms": _ms(started)}
    except Exception as exc:
        return {"status": "down", "latency_ms": _ms(started), "error": type(exc).__name__}
    finally:
        await client.aclose()


async def _check_polymarket(gamma_base: str, clob_base: str) -> dict[str, Any]:
    gamma = await _ping_json(gamma_base, "/sports")
    clob = await _ping_text(clob_base, "/ok")
    status = "ok" if gamma["status"] == "ok" and clob["status"] == "ok" else "degraded"
    if gamma["status"] != "ok" and clob["status"] != "ok":
        status = "down"
    return {"status": status, "gamma": gamma, "clob": clob}


async def _ping_json(base_url: str, path: str) -> dict[str, Any]:
    started = time.perf_counter()
    client = ResilientHttpClient(
        base_url=base_url,
        timeout_seconds=8.0,
        requests_per_second=4.0,
        max_attempts=2,
    )
    try:
        payload = await client.get(path)
        ok = isinstance(payload, list) or isinstance(payload, dict)
        return {
            "status": "ok" if ok else "down",
            "latency_ms": _ms(started),
        }
    except Exception as exc:
        return {"status": "down", "latency_ms": _ms(started), "error": type(exc).__name__}
    finally:
        await client.aclose()


async def _ping_text(base_url: str, path: str) -> dict[str, Any]:
    started = time.perf_counter()
    client = ResilientHttpClient(
        base_url=base_url,
        timeout_seconds=8.0,
        requests_per_second=4.0,
        max_attempts=2,
    )
    try:
        payload = await client.get(path, accept_text=True)
        ok = isinstance(payload, str) and payload.strip().upper() == "OK"
        return {"status": "ok" if ok else "down", "latency_ms": _ms(started)}
    except Exception as exc:
        return {"status": "down", "latency_ms": _ms(started), "error": type(exc).__name__}
    finally:
        await client.aclose()


async def _check_telegram() -> dict[str, Any]:
    settings = get_settings()
    if not settings.telegram_configured:
        return {
            "status": "unconfigured",
            "detail": "Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env",
        }
    started = time.perf_counter()
    client = TelegramClient(settings)
    try:
        me = await client.get_me()
        return {
            "status": "ok",
            "latency_ms": _ms(started),
            "bot": me.get("username"),
        }
    except TelegramError as exc:
        return {"status": "down", "latency_ms": _ms(started), "error": str(exc)}
    except Exception as exc:
        return {"status": "down", "latency_ms": _ms(started), "error": type(exc).__name__}
    finally:
        await client.aclose()


def _ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)
