from __future__ import annotations

import pytest

from app.core.http import CircuitBreaker, CircuitOpenError


@pytest.mark.asyncio
async def test_circuit_breaker_opens_after_threshold() -> None:
    breaker = CircuitBreaker(failure_threshold=2, reset_seconds=60)
    await breaker.record_failure()
    await breaker.before_call()
    await breaker.record_failure()
    with pytest.raises(CircuitOpenError):
        await breaker.before_call()
    await breaker.record_success()
    await breaker.before_call()
