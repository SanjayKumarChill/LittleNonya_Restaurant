from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import tokens_match, validate_admin_origin, validate_csrf_token
from app.database import get_db_session
from app.models.admin import (
    AdminAuditLog,
    AdminPermission,
    AdminRole,
    AdminRolePermission,
    AdminUser,
)
from app.services.admin_auth import AdminPrincipal, _request_ip, get_current_admin


def _authorization_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authorization service temporarily unavailable",
    )


def _audit_denial(
    request: Request,
    principal: AdminPrincipal,
    required_permissions: Sequence[str],
) -> AdminAuditLog:
    user_agent = request.headers.get("user-agent")
    return AdminAuditLog(
        admin_user_id=principal.id,
        action_code="auth.authorization_denied",
        entity_type="admin_rbac",
        entity_id=principal.id if isinstance(principal.id, UUID) else None,
        after_json={"outcome": "denied", "permissions": list(required_permissions)},
        ip_address=_request_ip(request),
        user_agent=user_agent[:1024] if user_agent else None,
    )


def validate_write_request(request: Request) -> None:
    """Enforce allowed Origin/Referer and double-submit CSRF token for unsafe admin requests."""
    validate_admin_origin(request)
    raw_token = request.cookies.get(settings.admin_session_cookie_name)
    if raw_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    header_token = request.headers.get(settings.admin_csrf_header_name)
    cookie_token = request.cookies.get(settings.admin_csrf_cookie_name)
    if not header_token or not cookie_token or not validate_csrf_token(raw_token, cookie_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )
    if not tokens_match(header_token, cookie_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )


async def get_authenticated_admin(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> AdminPrincipal:
    try:
        return await get_current_admin(request, session)
    except SQLAlchemyError as exc:
        raise _authorization_unavailable(exc) from exc


async def resolve_effective_permissions(session: AsyncSession, admin_user_id: UUID) -> set[str]:
    stmt = (
        select(AdminRolePermission.permission_code)
        .join(AdminUser, AdminUser.role_code == AdminRolePermission.role_code)
        .join(AdminRole, AdminRole.role_code == AdminRolePermission.role_code)
        .join(AdminPermission, AdminPermission.permission_code == AdminRolePermission.permission_code)
        .where(
            AdminUser.id == admin_user_id,
            AdminUser.is_active.is_(True),
            AdminRole.is_active.is_(True),
            AdminPermission.is_active.is_(True),
        )
    )
    result = await session.execute(stmt)
    return {str(row[0]) for row in result.all()}


def _require_permissions(
    permission_codes: Sequence[str],
    *,
    require_all: bool = False,
    enforce_csrf: bool = False,
) -> Callable[..., Awaitable[AdminPrincipal]]:
    required = tuple(dict.fromkeys(permission_codes))
    if not required or any(not isinstance(code, str) or not code for code in required):
        raise ValueError("At least one non-empty permission code is required")

    async def dependency(
        request: Request,
        principal: AdminPrincipal = Depends(get_authenticated_admin),
        session: AsyncSession = Depends(get_db_session),
    ) -> AdminPrincipal:
        if enforce_csrf:
            validate_write_request(request)
        try:
            granted = await resolve_effective_permissions(session, principal.id)
        except SQLAlchemyError as exc:
            raise _authorization_unavailable(exc) from exc
        allowed = (
            all(code in granted for code in required)
            if require_all
            else any(code in granted for code in required)
        )
        if not allowed:
            try:
                session.add(_audit_denial(request, principal, required))
                await session.commit()
            except SQLAlchemyError:
                await session.rollback()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return principal

    return dependency


def require_permission(permission_code: str) -> Callable[..., Awaitable[AdminPrincipal]]:
    return _require_permissions((permission_code,))


def require_any_permission(*permission_codes: str) -> Callable[..., Awaitable[AdminPrincipal]]:
    required = tuple(dict.fromkeys(permission_codes))
    if not required:
        raise ValueError("At least one permission code is required")
    return _require_permissions(required, require_all=False)


def require_all_permissions(*permission_codes: str) -> Callable[..., Awaitable[AdminPrincipal]]:
    required = tuple(dict.fromkeys(permission_codes))
    if not required:
        raise ValueError("At least one permission code is required")
    return _require_permissions(required, require_all=True)


def require_write_permission(permission_code: str) -> Callable[..., Awaitable[AdminPrincipal]]:
    return _require_permissions((permission_code,), enforce_csrf=True)


def require_any_write_permission(*permission_codes: str) -> Callable[..., Awaitable[AdminPrincipal]]:
    required = tuple(dict.fromkeys(permission_codes))
    if not required:
        raise ValueError("At least one permission code is required")
    return _require_permissions(required, require_all=False, enforce_csrf=True)
