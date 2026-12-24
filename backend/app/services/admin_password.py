from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.admin import AdminSession, AdminUser
from app.schemas.admin_password import AdminPasswordChangeRequest
from app.services.admin_auth import AdminPrincipal, _audit_event


class PasswordChangeRejected(Exception):
    """Internal marker for a safe password-change failure."""


async def change_admin_password(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
    payload: AdminPasswordChangeRequest,
) -> None:
    result = await session.execute(
        select(AdminUser).where(AdminUser.id == principal.id, AdminUser.is_active.is_(True))
    )
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.current_password, user.password_hash):
        raise PasswordChangeRejected
    if verify_password(payload.new_password, user.password_hash):
        raise PasswordChangeRejected

    try:
        now = datetime.now(timezone.utc)
        await session.execute(
            update(AdminUser)
            .where(AdminUser.id == principal.id, AdminUser.is_active.is_(True))
            .values(password_hash=hash_password(payload.new_password))
        )
        await session.execute(
            update(AdminSession)
            .where(
                AdminSession.admin_user_id == principal.id,
                AdminSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        session.add(
            _audit_event(
                request,
                action_code="auth.password_changed",
                admin_user_id=principal.id,
                entity_id=principal.id,
                outcome="success",
            )
        )
        await session.flush()
        await session.commit()
    except SQLAlchemyError:
        await session.rollback()
        raise
