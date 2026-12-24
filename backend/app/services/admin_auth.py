import ipaddress
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, Request, status
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    generate_session_token,
    session_token_hash,
    tokens_match,
    verify_password_or_dummy,
)
from app.models.admin import AdminAuditLog, AdminRole, AdminSession, AdminUser
from app.schemas.admin_auth import AdminLoginRequest


class AuthenticationFailure(Exception):
    """Internal marker for the single public authentication failure response."""


@dataclass(frozen=True)
class AdminPrincipal:
    id: UUID
    email: str
    username: str
    role_code: str
    session_id: UUID


def _request_ip(request: Request) -> str | None:
    host = request.client.host if request.client else None
    if not host:
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return None
    return host


def _audit_event(
    request: Request,
    *,
    action_code: str,
    admin_user_id: UUID | None = None,
    entity_id: UUID | None = None,
    outcome: str,
) -> AdminAuditLog:
    user_agent = request.headers.get("user-agent")
    return AdminAuditLog(
        admin_user_id=admin_user_id,
        action_code=action_code,
        entity_type="admin_auth",
        entity_id=entity_id,
        after_json={"outcome": outcome},
        ip_address=_request_ip(request),
        user_agent=user_agent[:1024] if user_agent else None,
    )


def _generic_auth_failure() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password",
        headers={"WWW-Authenticate": "Session"},
    )


async def authenticate_admin(
    session: AsyncSession,
    request: Request,
    payload: AdminLoginRequest,
) -> tuple[str, AdminUser, AdminRole]:
    result = await session.execute(
        select(AdminUser, AdminRole)
        .join(AdminRole, AdminRole.role_code == AdminUser.role_code)
        .where(func.lower(AdminUser.email) == payload.email)
    )
    row = result.first()
    user = row[0] if row else None
    role = row[1] if row else None
    now = datetime.now(timezone.utc)
    password_ok = verify_password_or_dummy(
        payload.password,
        user.password_hash if user is not None else None,
    )
    locked = bool(user and user.locked_until and user.locked_until > now)

    if (
        user is None
        or role is None
        or not user.is_active
        or not role.is_active
        or locked
        or not password_ok
    ):
        if user is not None and user.is_active and role is not None and role.is_active and not locked:
            lock_until = now + timedelta(seconds=settings.admin_lockout_duration_seconds)
            failed_update = (
                update(AdminUser)
                .where(AdminUser.id == user.id)
                .values(
                    failed_login_count=case(
                        (AdminUser.failed_login_count + 1 >= settings.admin_lockout_threshold, settings.admin_lockout_threshold),
                        else_=AdminUser.failed_login_count + 1,
                    ),
                    locked_until=case(
                        (AdminUser.failed_login_count + 1 >= settings.admin_lockout_threshold, lock_until),
                        else_=AdminUser.locked_until,
                    ),
                )
                .returning(AdminUser.failed_login_count, AdminUser.locked_until)
            )
            failed_result = await session.execute(failed_update)
            failed_row = failed_result.one()
            session.add(
                _audit_event(
                    request,
                    action_code="auth.login_failed",
                    admin_user_id=user.id,
                    entity_id=user.id,
                    outcome="failure",
                )
            )
            if failed_row.locked_until is not None:
                session.add(
                    _audit_event(
                        request,
                        action_code="auth.account_locked",
                        admin_user_id=user.id,
                        entity_id=user.id,
                        outcome="locked",
                    )
                )
        else:
            session.add(
                _audit_event(
                    request,
                    action_code="auth.login_failed",
                    admin_user_id=user.id if user else None,
                    entity_id=user.id if user else None,
                    outcome="failure",
                )
            )
        await session.commit()
        raise AuthenticationFailure

    raw_token = generate_session_token()
    token_hash = session_token_hash(raw_token)
    expires_at = now + timedelta(seconds=settings.admin_session_duration_seconds)
    await session.execute(
        update(AdminUser)
        .where(AdminUser.id == user.id)
        .values(failed_login_count=0, locked_until=None, last_login_at=now)
    )
    admin_session = AdminSession(
        admin_user_id=user.id,
        session_token_hash=token_hash,
        created_at=now,
        last_activity_at=now,
        expires_at=expires_at,
    )
    session.add(admin_session)
    session.add(
        _audit_event(
            request,
            action_code="auth.login_succeeded",
            admin_user_id=user.id,
            entity_id=user.id,
            outcome="success",
        )
    )
    await session.flush()
    await session.commit()
    return raw_token, user, role


async def find_current_admin(
    session: AsyncSession,
    raw_token: str | None,
    *,
    touch: bool = True,
) -> AdminPrincipal | None:
    if not raw_token:
        return None
    token_hash = session_token_hash(raw_token)
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(AdminSession, AdminUser, AdminRole)
        .join(AdminUser, AdminUser.id == AdminSession.admin_user_id)
        .join(AdminRole, AdminRole.role_code == AdminUser.role_code)
        .where(
            AdminSession.session_token_hash == token_hash,
            AdminSession.revoked_at.is_(None),
            AdminSession.expires_at > now,
            AdminUser.is_active.is_(True),
            AdminRole.is_active.is_(True),
        )
    )
    row = result.first()
    if not row:
        return None
    admin_session, user, role = row
    if not tokens_match(admin_session.session_token_hash, token_hash):
        return None

    last_activity = getattr(admin_session, "last_activity_at", None)
    if last_activity is not None:
        if last_activity.tzinfo is None:
            last_activity = last_activity.replace(tzinfo=timezone.utc)
        idle_limit = timedelta(seconds=settings.admin_session_idle_timeout_seconds)
        if now - last_activity > idle_limit:
            await session.execute(
                update(AdminSession)
                .where(AdminSession.id == admin_session.id, AdminSession.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            await session.commit()
            return None
        if touch and (now - last_activity) >= timedelta(seconds=10):
            await session.execute(
                update(AdminSession)
                .where(AdminSession.id == admin_session.id, AdminSession.revoked_at.is_(None))
                .values(last_activity_at=now)
            )
            await session.commit()

    return AdminPrincipal(
        id=user.id,
        email=user.email,
        username=user.username,
        role_code=role.role_code,
        session_id=admin_session.id,
    )


async def get_current_admin(
    request: Request,
    session: AsyncSession,
) -> AdminPrincipal:
    principal = await find_current_admin(session, request.cookies.get(settings.admin_session_cookie_name))
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Session"},
        )
    return principal


async def revoke_admin_session(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
) -> None:
    await session.execute(
        update(AdminSession)
        .where(AdminSession.id == principal.session_id, AdminSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    session.add(
        _audit_event(
            request,
            action_code="auth.logout",
            admin_user_id=principal.id,
            entity_id=principal.id,
            outcome="success",
        )
    )
    await session.commit()
