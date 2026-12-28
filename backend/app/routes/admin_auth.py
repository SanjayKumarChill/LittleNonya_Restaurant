from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    generate_csrf_token,
    session_token_hash,
    tokens_match,
    validate_admin_origin,
    validate_csrf_token,
)
from app.database import get_db_session
from app.schemas.admin_auth import (
    AdminLoginAdminResponse,
    AdminLoginRequest,
    AdminLoginResponse,
    AdminSafeResponse,
)
from app.schemas.admin_sessions import AdminSessionListResponse, AdminSessionResponse, RevokeOthersResponse
from app.schemas.admin_password import AdminPasswordChangeRequest, AdminPasswordChangeResponse
from app.schemas.admin_password_reset import (
    AdminPasswordForgotRequest,
    AdminPasswordResetRequest,
    AdminPasswordResetResponse,
)
from app.services.admin_auth import (
    AdminPrincipal,
    AuthenticationFailure,
    authenticate_admin,
    find_current_admin,
    get_current_admin,
    revoke_admin_session,
)
from app.services.admin_rbac import resolve_effective_permissions
from app.services.admin_sessions import list_owned_sessions, revoke_other_sessions, revoke_owned_session
from app.services.admin_password import PasswordChangeRejected, change_admin_password
from app.services.admin_password_reset import PasswordResetRejected, request_password_reset, reset_admin_password
from app.services.admin_rate_limit import RateLimitExceeded, enforce_auth_rate_limits
from app.services.email import get_email_provider
from app.services.admin_bootstrap import ensure_admin_access

router = APIRouter(prefix="/admin/auth", tags=["admin authentication"])


def _database_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authentication service temporarily unavailable",
    )


def _rate_limited(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many authentication attempts. Please try again later.",
        headers={"Retry-After": str(max(1, retry_after))},
    )


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.admin_session_cookie_name,
        value=raw_token,
        max_age=settings.admin_session_duration_seconds,
        httponly=True,
        secure=settings.admin_cookie_secure,
        samesite=settings.admin_cookie_samesite,
        path=settings.admin_cookie_path,
        domain=settings.admin_cookie_domain,
    )


def _set_csrf_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.admin_csrf_cookie_name,
        value=generate_csrf_token(raw_token),
        max_age=settings.admin_session_duration_seconds,
        httponly=False,
        secure=settings.admin_cookie_secure,
        samesite=settings.admin_cookie_samesite,
        path=settings.admin_csrf_cookie_path,
        domain=settings.admin_cookie_domain,
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.admin_session_cookie_name,
        path=settings.admin_cookie_path,
        domain=settings.admin_cookie_domain,
        secure=settings.admin_cookie_secure,
        httponly=True,
        samesite=settings.admin_cookie_samesite,
    )


def _clear_csrf_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.admin_csrf_cookie_name,
        path=settings.admin_csrf_cookie_path,
        domain=settings.admin_cookie_domain,
        secure=settings.admin_cookie_secure,
        httponly=False,
        samesite=settings.admin_cookie_samesite,
    )


def _validate_authenticated_csrf(request: Request, raw_token: str | None) -> None:
    if raw_token is None:
        return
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


async def _required_current_admin(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> AdminPrincipal:
    try:
        return await get_current_admin(request, session)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc


@router.post(
    "/login",
    response_model=AdminLoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate an administrator",
)
async def login(
    request: Request,
    response: Response,
    payload: AdminLoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AdminLoginResponse:
    validate_admin_origin(request)
    try:
        if settings.app_env != "test" and settings.admin_password:
            await ensure_admin_access(session, payload.email)
        raw_token, user, role = await authenticate_admin(session, request, payload)
    except AuthenticationFailure as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Session"},
        ) from exc
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    _set_session_cookie(response, raw_token)
    _set_csrf_cookie(response, raw_token)
    return AdminLoginResponse(
        admin=AdminLoginAdminResponse(
            id=user.id,
            email=user.email,
            username=user.username,
            role_code=role.role_code,
        )
    )


@router.post(
    "/password/forgot",
    response_model=AdminPasswordResetResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request administrator password-reset instructions",
    description=(
        "Always returns the same response. Eligible accounts are handled internally; "
        "reset tokens expire after the configured lifetime and are never returned by this API."
    ),
)
async def forgot_password(
    request: Request,
    payload: AdminPasswordForgotRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AdminPasswordResetResponse:
    validate_admin_origin(request)
    try:
        retry_after = await enforce_auth_rate_limits(
            session, request, action="forgot", account_identifier=payload.email
        )
        if retry_after:
            raise RateLimitExceeded
        await request_password_reset(session, request, payload, get_email_provider())
    except RateLimitExceeded as exc:
        raise _rate_limited(exc.retry_after) from exc
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    return AdminPasswordResetResponse(
        message="If the account is eligible, reset instructions will be sent."
    )


@router.post(
    "/password/reset",
    response_model=AdminPasswordResetResponse,
    status_code=status.HTTP_200_OK,
    summary="Complete an administrator password reset",
    description=(
        "Consumes a single-use reset token atomically with the password update and "
        "revokes all administrator sessions. Invalid token conditions use one generic response."
    ),
)
async def reset_password(
    request: Request,
    response: Response,
    payload: AdminPasswordResetRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AdminPasswordResetResponse:
    validate_admin_origin(request)
    try:
        retry_after = await enforce_auth_rate_limits(
            session, request, action="reset", account_identifier=session_token_hash(payload.token)
        )
        if retry_after:
            raise RateLimitExceeded
        await reset_admin_password(session, request, payload)
    except RateLimitExceeded as exc:
        raise _rate_limited(exc.retry_after) from exc
    except PasswordResetRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to reset password",
        ) from exc
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    _clear_session_cookie(response)
    _clear_csrf_cookie(response)
    return AdminPasswordResetResponse(message="Password reset successfully. Please sign in again.")


@router.get(
    "/me",
    response_model=AdminSafeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get the authenticated administrator",
)
async def me_with_permissions(
    principal: AdminPrincipal = Depends(_required_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> AdminSafeResponse:
    try:
        permissions = sorted(await resolve_effective_permissions(session, principal.id))
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    return AdminSafeResponse(
        id=principal.id,
        email=principal.email,
        username=principal.username,
        role_code=principal.role_code,
        permissions=permissions,
        idle_timeout_seconds=settings.admin_session_idle_timeout_seconds,
    )


@router.post(
    "/password/change",
    response_model=AdminPasswordChangeResponse,
    status_code=status.HTTP_200_OK,
    summary="Change the authenticated administrator's password",
)
async def change_password(
    request: Request,
    response: Response,
    payload: AdminPasswordChangeRequest,
    principal: AdminPrincipal = Depends(_required_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> AdminPasswordChangeResponse:
    validate_admin_origin(request)
    _validate_authenticated_csrf(request, request.cookies.get(settings.admin_session_cookie_name))
    try:
        await change_admin_password(session, request, principal, payload)
    except PasswordChangeRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect or the new password is not allowed",
        ) from exc
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    _clear_session_cookie(response)
    _clear_csrf_cookie(response)
    return AdminPasswordChangeResponse()


@router.get(
    "/sessions",
    response_model=AdminSessionListResponse,
    status_code=status.HTTP_200_OK,
    summary="List the authenticated administrator's sessions",
)
async def sessions(
    principal: AdminPrincipal = Depends(_required_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> AdminSessionListResponse:
    try:
        owned_sessions = await list_owned_sessions(session, principal)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    return AdminSessionListResponse(
        sessions=[
            AdminSessionResponse(
                id=item.id,
                created_at=item.created_at,
                expires_at=item.expires_at,
                revoked_at=item.revoked_at,
                is_current=item.id == principal.session_id,
            )
            for item in owned_sessions
        ]
    )


@router.post(
    "/sessions/revoke-others",
    response_model=RevokeOthersResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke all other active administrator sessions",
)
async def revoke_others(
    request: Request,
    principal: AdminPrincipal = Depends(_required_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> RevokeOthersResponse:
    validate_admin_origin(request)
    _validate_authenticated_csrf(request, request.cookies.get(settings.admin_session_cookie_name))
    try:
        revoked_count = await revoke_other_sessions(session, request, principal)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    return RevokeOthersResponse(revoked_count=revoked_count)


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke one of the authenticated administrator's sessions",
)
async def revoke_session(
    session_id: UUID,
    request: Request,
    response: Response,
    principal: AdminPrincipal = Depends(_required_current_admin),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    validate_admin_origin(request)
    raw_token = request.cookies.get(settings.admin_session_cookie_name)
    _validate_authenticated_csrf(request, raw_token)
    try:
        owned = await revoke_owned_session(session, request, principal, session_id)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if not owned:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    if session_id == principal.session_id:
        _clear_session_cookie(response)
        _clear_csrf_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the current administrator session",
)
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    validate_admin_origin(request)
    raw_token = request.cookies.get(settings.admin_session_cookie_name)
    _validate_authenticated_csrf(request, raw_token)
    try:
        principal = await find_current_admin(
            session,
            raw_token,
        )
        if principal is not None:
            await revoke_admin_session(session, request, principal)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    _clear_session_cookie(response)
    _clear_csrf_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
