from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.admin_rate_limit import (
    RateLimitExceeded,
    _consume_database_bucket,
    _digest,
)


def test_rate_limit_digest_does_not_contain_raw_identifier() -> None:
    raw_email = "admin@example.com"
    digest = _digest("login:account", raw_email)
    assert len(digest) == 64
    assert raw_email not in digest


@pytest.mark.asyncio
async def test_counter_allows_requests_under_threshold() -> None:
    now = datetime.now(timezone.utc)
    result = MagicMock()
    result.first.return_value = SimpleNamespace(counter=1, expires_at=now + timedelta(minutes=10))
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)

    assert await _consume_database_bucket(
        session,
        key_hash="a" * 64,
        limit=5,
        now=now,
        window_seconds=900,
    ) == 0


@pytest.mark.asyncio
async def test_counter_returns_rate_limit_after_threshold_and_commits_bucket() -> None:
    now = datetime.now(timezone.utc)
    result = MagicMock()
    result.first.return_value = SimpleNamespace(counter=6, expires_at=now + timedelta(minutes=10))
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    with pytest.raises(RateLimitExceeded) as exc_info:
        await _consume_database_bucket(
            session,
            key_hash="b" * 64,
            limit=5,
            now=now,
            window_seconds=900,
        )
    assert exc_info.value.retry_after > 0


@pytest.mark.asyncio
async def test_expired_counter_is_reset_atomically() -> None:
    now = datetime.now(timezone.utc)
    expired = MagicMock()
    expired.first.return_value = None
    reset = MagicMock()
    reset.first.return_value = SimpleNamespace(counter=1, expires_at=now + timedelta(minutes=15))
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[expired, reset])

    assert await _consume_database_bucket(
        session,
        key_hash="c" * 64,
        limit=5,
        now=now,
        window_seconds=900,
    ) == 0
    assert session.execute.await_count == 2
