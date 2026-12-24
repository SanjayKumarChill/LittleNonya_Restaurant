from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import AdminAuditLog, AdminSession
from app.services.admin_auth import AdminPrincipal


def _request_user_agent(request: Request) -> str | None:
    user_agent = request.headers.get("user-agent")
    return user_agent[:1024] if user_agent else None


def _session_audit(
    request: Request,
    principal: AdminPrincipal,
    *,
    action_code: str,
    entity_id: UUID,
    outcome: str,
    revoked_count: int | None = None,
) -> AdminAuditLog:
    after = {"outcome": outcome}
    if revoked_count is not None:
        after["revoked_count"] = revoked_count
    return AdminAuditLog(
        admin_user_id=principal.id,
        action_code=action_code,
        entity_type="admin_session",
        entity_id=entity_id,
        after_json=after,
        user_agent=_request_user_agent(request),
    )


async def list_owned_sessions(
    session: AsyncSession,
    principal: AdminPrincipal,
) -> list[AdminSession]:
    result = await session.execute(
        select(AdminSession)
        .where(AdminSession.admin_user_id == principal.id)
        .order_by(AdminSession.created_at.desc())
    )
    return list(result.scalars().all())


async def revoke_owned_session(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
    session_id: UUID,
) -> bool:
    """Revoke an owned active session atomically; return false only when ownership is absent."""
    now = datetime.now(timezone.utc)
    result = await session.execute(
        update(AdminSession)
        .where(
            AdminSession.id == session_id,
            AdminSession.admin_user_id == principal.id,
            AdminSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
        .returning(AdminSession.id)
    )
    row = result.first()
    if row is not None:
        session.add(
            _session_audit(
                request,
                principal,
                action_code="auth.session_revoked",
                entity_id=session_id,
                outcome="revoked",
            )
        )
        await session.commit()
        return True

    # This read is only to distinguish an owned already-revoked session from an
    # unknown/foreign session. The security boundary remains in the ownership-
    # constrained UPDATE above.
    existing = await session.execute(
        select(AdminSession.id).where(
            AdminSession.id == session_id,
            AdminSession.admin_user_id == principal.id,
        )
    )
    if existing.first() is not None:
        return True
    return False


async def revoke_other_sessions(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
) -> int:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        update(AdminSession)
        .where(
            AdminSession.admin_user_id == principal.id,
            AdminSession.id != principal.session_id,
            AdminSession.revoked_at.is_(None),
            AdminSession.expires_at > now,
        )
        .values(revoked_at=now)
    )
    revoked_count = int(result.rowcount or 0)
    session.add(
        _session_audit(
            request,
            principal,
            action_code="auth.sessions_revoked_others",
            entity_id=principal.id,
            outcome="revoked_others",
            revoked_count=revoked_count,
        )
    )
    await session.commit()
    return revoked_count
