from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import Request
from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    generate_password_reset_token,
    hash_password,
    session_token_hash,
    verify_password,
)
from app.models.admin import AdminAuditLog, AdminPasswordResetToken, AdminSession, AdminUser
from app.schemas.admin_password_reset import AdminPasswordForgotRequest, AdminPasswordResetRequest
from app.services.admin_auth import AdminPrincipal, _audit_event
from app.services.email import EmailProvider


class PasswordResetRejected(Exception):
    """Internal marker for all invalid or unsafe reset attempts."""


def build_password_reset_url(raw_token: str) -> str:
    return f"{settings.admin_password_reset_frontend_url}#token={quote(raw_token, safe='')}"


def _reset_failure_audit(request: Request, admin_user_id=None) -> AdminAuditLog:
    return _audit_event(
        request,
        action_code="auth.password_reset_failed",
        admin_user_id=admin_user_id,
        entity_id=admin_user_id,
        outcome="failure",
    )


async def request_password_reset(
    session: AsyncSession,
    request: Request,
    payload: AdminPasswordForgotRequest,
    email_provider: EmailProvider,
) -> None:
    result = await session.execute(
        select(AdminUser).where(
            func.lower(AdminUser.email) == payload.email,
            AdminUser.is_active.is_(True),
        )
    )
    user = result.scalar_one_or_none()
    raw_token: str | None = None
    if user is not None:
        now = datetime.now(timezone.utc)
        raw_token = generate_password_reset_token()
        await session.execute(
            update(AdminPasswordResetToken)
            .where(
                AdminPasswordResetToken.admin_user_id == user.id,
                AdminPasswordResetToken.used_at.is_(None),
                AdminPasswordResetToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        session.add(
            AdminPasswordResetToken(
                admin_user_id=user.id,
                token_hash=session_token_hash(raw_token),
                expires_at=now + timedelta(minutes=settings.admin_password_reset_token_ttl_minutes),
                created_at=now,
            )
        )
    session.add(
        _audit_event(
            request,
            action_code="auth.password_reset_requested",
            outcome="accepted",
        )
    )
    try:
        await session.flush()
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise

    if user is not None and raw_token is not None:
        try:
            await email_provider.send_password_reset(user.email, build_password_reset_url(raw_token))
        except Exception:
            # Delivery is deliberately decoupled from the public response and
            # no recipient, token, URL, or provider error is logged.
            return


async def reset_admin_password(
    session: AsyncSession,
    request: Request,
    payload: AdminPasswordResetRequest,
) -> None:
    now = datetime.now(timezone.utc)
    token_digest = session_token_hash(payload.token)
    result = await session.execute(
        select(AdminPasswordResetToken, AdminUser)
        .join(AdminUser, AdminUser.id == AdminPasswordResetToken.admin_user_id)
        .where(
            AdminPasswordResetToken.token_hash == token_digest,
            AdminPasswordResetToken.used_at.is_(None),
            AdminPasswordResetToken.revoked_at.is_(None),
            AdminPasswordResetToken.expires_at > now,
            AdminUser.is_active.is_(True),
        )
        .with_for_update()
    )
    row = result.first()
    if row is None:
        session.add(_reset_failure_audit(request))
        await session.commit()
        raise PasswordResetRejected

    reset_token, user = row
    if verify_password(payload.new_password, user.password_hash):
        session.add(_reset_failure_audit(request, user.id))
        await session.commit()
        raise PasswordResetRejected

    try:
        consumed = await session.execute(
            update(AdminPasswordResetToken)
            .where(
                AdminPasswordResetToken.id == reset_token.id,
                AdminPasswordResetToken.used_at.is_(None),
                AdminPasswordResetToken.revoked_at.is_(None),
                AdminPasswordResetToken.expires_at > now,
            )
            .values(used_at=now)
            .returning(AdminPasswordResetToken.id)
        )
        if consumed.first() is None:
            raise PasswordResetRejected
        await session.execute(
            update(AdminUser)
            .where(AdminUser.id == user.id, AdminUser.is_active.is_(True))
            .values(password_hash=hash_password(payload.new_password))
        )
        await session.execute(
            update(AdminSession)
            .where(
                AdminSession.admin_user_id == user.id,
                AdminSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        session.add(
            _audit_event(
                request,
                action_code="auth.password_reset_completed",
                admin_user_id=user.id,
                entity_id=user.id,
                outcome="success",
            )
        )
        await session.flush()
        await session.commit()
    except PasswordResetRejected:
        await session.rollback()
        raise
    except SQLAlchemyError:
        await session.rollback()
        raise
