from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping
from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.logging import get_logger

logger = get_logger("http")


class CircuitOpenError(RuntimeError):
    """Raised when a provider circuit breaker is open."""


class TokenBucket:
    def __init__(self, rate_per_sec: float, capacity: float | None = None) -> None:
        self.rate_per_sec = rate_per_sec
        self.capacity = capacity if capacity is not None else max(rate_per_sec, 1.0)
        self._tokens = self.capacity
        self._updated = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            while True:
                now = time.monotonic()
                elapsed = now - self._updated
                self._tokens = min(self.capacity, self._tokens + elapsed * self.rate_per_sec)
                self._updated = now
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return
                wait_for = (1.0 - self._tokens) / self.rate_per_sec
                await asyncio.sleep(wait_for)


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, reset_seconds: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.reset_seconds = reset_seconds
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = asyncio.Lock()

    async def before_call(self) -> None:
        async with self._lock:
            if self._opened_at is None:
                return
            if time.monotonic() - self._opened_at >= self.reset_seconds:
                self._opened_at = None
                self._failures = 0
                return
            raise CircuitOpenError("circuit breaker is open")

    async def record_success(self) -> None:
        async with self._lock:
            self._failures = 0
            self._opened_at = None

    async def record_failure(self) -> None:
        async with self._lock:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._opened_at = time.monotonic()

    @property
    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        return time.monotonic() - self._opened_at < self.reset_seconds


def _retryable(exc: BaseException) -> bool:
    if isinstance(exc, CircuitOpenError):
        return False
    if isinstance(exc, httpx.TimeoutException | httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return False


class ResilientHttpClient:
    """HTTP client with timeout, retry, backoff, rate limit, and circuit breaker."""

    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: float,
        requests_per_second: float,
        headers: Mapping[str, str] | None = None,
        failure_threshold: int = 5,
        reset_seconds: float = 30.0,
        max_attempts: int = 4,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._headers = dict(headers or {})
        self._bucket = TokenBucket(requests_per_second)
        self.breaker = CircuitBreaker(failure_threshold, reset_seconds)
        self.max_attempts = max_attempts
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds),
            headers=self._headers,
            follow_redirects=True,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> ResilientHttpClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        accept_text: bool = False,
    ) -> Any:
        await self.breaker.before_call()
        await self._bucket.acquire()

        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.max_attempts),
            wait=wait_exponential_jitter(initial=0.5, max=8.0),
            retry=retry_if_exception(_retryable),
            reraise=True,
        ):
            with attempt:
                try:
                    response = await self._client.request(
                        method,
                        path,
                        params=params,
                        json=json,
                    )
                    if response.status_code == 429 or response.status_code >= 500:
                        response.raise_for_status()
                    if response.status_code >= 400:
                        response.raise_for_status()
                except Exception:
                    await self.breaker.record_failure()
                    logger.warning(
                        "http_request_failed",
                        method=method,
                        path=path,
                        attempt=attempt.retry_state.attempt_number,
                    )
                    raise

                await self.breaker.record_success()
                if accept_text:
                    return response.text
                if not response.content:
                    return None
                content_type = response.headers.get("content-type", "")
                if "application/json" in content_type:
                    return response.json()
                text = response.text.strip()
                if not text:
                    return None
                try:
                    return response.json()
                except ValueError:
                    return text

    async def get(
        self,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        accept_text: bool = False,
    ) -> Any:
        return await self.request("GET", path, params=params, accept_text=accept_text)

    async def post(self, path: str, *, json: Any = None) -> Any:
        return await self.request("POST", path, json=json)
