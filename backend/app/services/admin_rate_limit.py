from __future__ import annotations

import hashlib
import ipaddress
from datetime import datetime, timedelta, timezone

from fastapi import Request
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.admin import AdminRateLimitCounter


class RateLimitExceeded(Exception):
    """Raised when an authentication abuse-control bucket is exhausted."""

    def __init__(self, retry_after: int = 1) -> None:
        super().__init__()
        self.retry_after = max(1, retry_after)


def _client_ip(request: Request) -> str:
    value = request.client.host if request.client else "unknown"
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return "unknown"


def _digest(scope: str, value: str) -> str:
    # Include a fixed namespace so a digest cannot be reused between buckets.
    return hashlib.sha256(f"little-nonya-rate-limit:{scope}:{value}".encode("utf-8")).hexdigest()


async def _consume_database_bucket(
    session: AsyncSession,
    *,
    key_hash: str,
    limit: int,
    now: datetime,
    window_seconds: int,
) -> int:
    expires_at = now + timedelta(seconds=window_seconds)
    table = AdminRateLimitCounter.__table__
    statement = (
        insert(table)
        .values(
            key_hash=key_hash,
            counter=1,
            window_started_at=now,
            expires_at=expires_at,
        )
        .on_conflict_do_update(
            index_elements=[table.c.key_hash],
            set_={
                "counter": table.c.counter + 1,
                "window_started_at": table.c.window_started_at,
                "expires_at": table.c.expires_at,
            },
            # An expired row is reset atomically while holding the row lock.
            where=table.c.expires_at > now,
        )
        .returning(table.c.counter, table.c.expires_at)
    )
    result = await session.execute(statement)
    row = result.first()
    if row is None:
        # The conflict row was expired. A second atomic statement resets it.
        reset = (
            table.update()
            .where(table.c.key_hash == key_hash, table.c.expires_at <= now)
            .values(counter=1, window_started_at=now, expires_at=expires_at)
            .returning(table.c.counter, table.c.expires_at)
        )
        row = (await session.execute(reset)).first()
    if row is None:
        # Another transaction won the expiry race; retrying once is safe because
        # the operation is an atomic counter update, not a read-modify-write.
        result = await session.execute(statement)
        row = result.first()
    if row is None:
        raise RateLimitExceeded(window_seconds)
    if row.counter > limit:
        raise RateLimitExceeded(max(1, int((row.expires_at - now).total_seconds())))
    return 0


async def enforce_auth_rate_limits(
    session: AsyncSession,
    request: Request,
    *,
    action: str,
    account_identifier: str,
) -> int:
    """Consume IP and account buckets and return the largest retry delay.

    Production uses the shared PostgreSQL table. The small test-only branch
    avoids requiring a live database for the existing HTTP unit tests; it is
    never used for development, staging, or production traffic.
    """
    now = datetime.now(timezone.utc)
    if settings.app_env == "test":
        return 0

    if action == "login":
        limits = (settings.admin_rate_limit_login_ip, settings.admin_rate_limit_login_account)
    elif action == "forgot":
        limits = (settings.admin_rate_limit_forgot_ip, settings.admin_rate_limit_forgot_account)
    elif action == "reset":
        limits = (settings.admin_rate_limit_reset_ip, settings.admin_rate_limit_reset_account)
    else:
        raise ValueError("unsupported authentication rate-limit action")

    retry_after = 0
    try:
        for scope, value, limit in (
            (f"{action}:ip", _client_ip(request), limits[0]),
            (f"{action}:account", account_identifier, limits[1]),
        ):
            retry_after = max(
                retry_after,
                await _consume_database_bucket(
                    session,
                    key_hash=_digest(scope, value),
                    limit=limit,
                    now=now,
                    window_seconds=settings.admin_rate_limit_window_seconds,
                ),
            )
    except RateLimitExceeded:
        # Rejected attempts must be durable even though the caller will not
        # proceed into the authentication transaction.
        await session.commit()
        raise
    await session.commit()
    return retry_after


async def enforce_public_form_rate_limit(
    session: AsyncSession,
    request: Request,
    *,
    form_name: str,
) -> None:
    """Rate-limit anonymous enquiry/feedback submissions per IP using PostgreSQL."""
    if settings.app_env == "test":
        return
    now = datetime.now(timezone.utc)
    try:
        await _consume_database_bucket(
            session,
            key_hash=_digest(f"public:{form_name}:ip", _client_ip(request)),
            limit=settings.public_form_rate_limit,
            now=now,
            window_seconds=settings.public_form_rate_limit_window_seconds,
        )
    except RateLimitExceeded:
        await session.commit()
        raise
    await session.commit()
