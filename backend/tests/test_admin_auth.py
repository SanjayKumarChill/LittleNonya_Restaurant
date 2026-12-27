from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import (
    generate_csrf_token,
    hash_password,
    session_token_hash,
    verify_password,
)
from app.services.admin_auth import AuthenticationFailure, authenticate_admin, find_current_admin


ORIGIN = "http://localhost:5500"
ADMIN_ID = uuid4()
SESSION_ID = uuid4()
USER = SimpleNamespace(
    id=ADMIN_ID,
    email="admin@example.com",
    username="admin",
    password_hash="argon2id-hash",
    is_active=True,
    locked_until=None,
    failed_login_count=0,
)
ROLE = SimpleNamespace(role_code="owner", is_active=True)
PRINCIPAL = SimpleNamespace(
    id=ADMIN_ID,
    email=USER.email,
    username=USER.username,
    role_code=ROLE.role_code,
    session_id=SESSION_ID,
)


def test_password_hashing_and_malformed_hash_handling() -> None:
    password_hash = hash_password("correct-password")
    assert password_hash.startswith("$argon2id$")
    assert verify_password("correct-password", password_hash) is True
    assert verify_password("wrong-password", password_hash) is False
    assert verify_password("anything", "not-a-valid-argon2-hash") is False


@pytest.mark.asyncio
async def test_successful_login_sets_opaque_securely_configured_cookie(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "opaque-token-value"
    with patch(
        "app.routes.admin_auth.authenticate_admin",
        new=AsyncMock(return_value=(raw_token, USER, ROLE)),
    ):
        response = await client.post(
            f"{api_prefix}/admin/auth/login",
            json={"email": USER.email, "password": "correct-password"},
            headers={"Origin": ORIGIN},
        )
    assert response.status_code == 200
    assert response.json()["admin"] == {
        "id": str(ADMIN_ID),
        "email": USER.email,
        "username": USER.username,
        "role_code": "owner",
    }
    cookie = response.headers["set-cookie"]
    assert "little_nonya_admin_session=opaque-token-value" in cookie
    assert "HttpOnly" in cookie
    assert "Path=/api/v1/admin" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=3600" in cookie
    assert "Secure" not in cookie
    assert "little_nonya_admin_csrf=" in response.headers.get("set-cookie")


@pytest.mark.asyncio
async def test_login_sets_csrf_cookie_readable_by_admin_frontend(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "opaque-token-value"
    with patch(
        "app.routes.admin_auth.authenticate_admin",
        new=AsyncMock(return_value=(raw_token, USER, ROLE)),
    ), patch(
        "app.routes.admin_auth.ensure_admin_access",
        new=AsyncMock(return_value=None),
    ):
        response = await client.post(
            f"{api_prefix}/admin/auth/login",
            json={"email": USER.email, "password": "correct-password"},
            headers={"Origin": ORIGIN},
        )
    assert response.status_code == 200
    cookies = response.headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith("little_nonya_admin_session="))
    csrf = next(c for c in cookies if c.startswith("little_nonya_admin_csrf="))
    assert "HttpOnly" in session
    assert "Path=/api/v1/admin" in session
    assert "HttpOnly" not in csrf
    assert "Path=/" in csrf


@pytest.mark.asyncio
async def test_authentication_failures_are_generic(client: AsyncClient, api_prefix: str) -> None:
    for failure in (AuthenticationFailure(),):
        with patch("app.routes.admin_auth.authenticate_admin", new=AsyncMock(side_effect=failure)):
            response = await client.post(
                f"{api_prefix}/admin/auth/login",
                json={"email": USER.email, "password": "wrong-password"},
                headers={"Origin": ORIGIN},
            )
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"


@pytest.mark.asyncio
async def test_invalid_origin_is_rejected_before_authentication(client: AsyncClient, api_prefix: str) -> None:
    auth = AsyncMock()
    with patch("app.routes.admin_auth.authenticate_admin", new=auth):
        response = await client.post(
            f"{api_prefix}/admin/auth/login",
            json={"email": USER.email, "password": "correct-password"},
            headers={"Origin": "https://evil.example"},
        )
    assert response.status_code == 403
    auth.assert_not_awaited()


@pytest.mark.asyncio
async def test_referer_fallback_is_supported_for_origin_validation(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch(
        "app.routes.admin_auth.authenticate_admin",
        new=AsyncMock(return_value=("token", USER, ROLE)),
    ):
        response = await client.post(
            f"{api_prefix}/admin/auth/login",
            json={"email": USER.email, "password": "correct-password"},
            headers={"Referer": f"{ORIGIN}/admin/login"},
        )
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_me_returns_only_safe_admin_fields(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.resolve_effective_permissions",
        new=AsyncMock(return_value={"menu.read", "restaurant.read"}),
    ):
        response = await client.get(
            f"{api_prefix}/admin/auth/me",
            cookies={"little_nonya_admin_session": "raw-token"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "id": str(ADMIN_ID),
        "email": USER.email,
        "username": "admin",
        "role_code": "owner",
        "permissions": ["menu.read", "restaurant.read"],
        "idle_timeout_seconds": 1800,
    }
    assert "password_hash" not in body
    assert "session_token" not in response.text


@pytest.mark.asyncio
async def test_missing_session_returns_401(client: AsyncClient, api_prefix: str) -> None:
    from app.services.admin_auth import get_current_admin

    request = MagicMock()
    request.cookies.get.return_value = None
    with pytest.raises(Exception) as exc_info:
        await get_current_admin(request, AsyncMock())
    assert exc_info.value.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_session_and_clears_cookie(client: AsyncClient, api_prefix: str) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.find_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.revoke_admin_session", new=AsyncMock()
    ) as revoke:
        response = await client.post(
            f"{api_prefix}/admin/auth/logout",
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
            cookies={
                "little_nonya_admin_session": raw_token,
                "little_nonya_admin_csrf": csrf_token,
            },
        )
    assert response.status_code == 204
    assert "little_nonya_admin_session=\"\";" in response.headers["set-cookie"]
    assert "little_nonya_admin_csrf=\"\";" in response.headers["set-cookie"]
    revoke.assert_awaited_once()


@pytest.mark.asyncio
async def test_repeated_logout_is_safe(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.admin_auth.find_current_admin", new=AsyncMock(return_value=None)):
        response = await client.post(
            f"{api_prefix}/admin/auth/logout",
            headers={"Origin": ORIGIN},
        )
    assert response.status_code == 204
    assert "little_nonya_admin_session=\"\";" in response.headers["set-cookie"]


@pytest.mark.asyncio
async def test_authenticated_logout_requires_matching_csrf_header(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.find_current_admin", new=AsyncMock(return_value=PRINCIPAL)) as find:
        response = await client.post(
            f"{api_prefix}/admin/auth/logout",
            headers={"Origin": ORIGIN},
            cookies={
                "little_nonya_admin_session": raw_token,
                "little_nonya_admin_csrf": csrf_token,
            },
        )
    assert response.status_code == 403
    find.assert_not_awaited()


@pytest.mark.asyncio
async def test_authenticated_logout_rejects_tampered_csrf_token(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.find_current_admin", new=AsyncMock(return_value=PRINCIPAL)) as find:
        response = await client.post(
            f"{api_prefix}/admin/auth/logout",
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token + "x"},
            cookies={
                "little_nonya_admin_session": raw_token,
                "little_nonya_admin_csrf": csrf_token,
            },
        )
    assert response.status_code == 403
    find.assert_not_awaited()


@pytest.mark.asyncio
async def test_authentication_database_error_is_safe(client: AsyncClient, api_prefix: str) -> None:
    with patch(
        "app.routes.admin_auth.authenticate_admin",
        new=AsyncMock(side_effect=SQLAlchemyError("secret database details")),
    ):
        response = await client.post(
            f"{api_prefix}/admin/auth/login",
            json={"email": USER.email, "password": "correct-password"},
            headers={"Origin": ORIGIN},
        )
    assert response.status_code == 503
    assert response.json() == {"detail": "Authentication service temporarily unavailable"}
    assert "secret" not in response.text


@pytest.mark.asyncio
async def test_success_login_stores_only_hash_and_audits_without_raw_token() -> None:
    first = MagicMock()
    first.first.return_value = (USER, ROLE)
    second = MagicMock()
    session = MagicMock()
    session.execute = AsyncMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.execute.side_effect = [first, second]
    added: list[object] = []
    session.add.side_effect = added.append
    request = MagicMock()
    request.client.host = "127.0.0.1"
    request.headers.get.side_effect = lambda key: "TestAgent" if key == "user-agent" else None
    with patch("app.services.admin_auth.verify_password_or_dummy", return_value=True):
        raw_token, _, _ = await authenticate_admin(
            session,
            request,
            SimpleNamespace(email=USER.email, password="correct-password"),
        )
    stored_session = next(item for item in added if item.__class__.__name__ == "AdminSession")
    assert stored_session.session_token_hash == session_token_hash(raw_token)
    assert raw_token not in stored_session.session_token_hash
    audit = next(item for item in added if item.__class__.__name__ == "AdminAuditLog")
    assert audit.after_json == {"outcome": "success"}
    assert "password" not in str(audit.after_json).lower()


@pytest.mark.asyncio
async def test_invalid_password_updates_lockout_atomically_and_returns_generic_failure() -> None:
    first = MagicMock()
    first.first.return_value = (USER, ROLE)
    update_result = MagicMock()
    update_result.one.return_value = SimpleNamespace(
        failed_login_count=5,
        locked_until=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.execute.side_effect = [first, update_result]
    request = MagicMock()
    request.client.host = "127.0.0.1"
    request.headers.get.return_value = None
    with patch("app.services.admin_auth.verify_password_or_dummy", return_value=False):
        with pytest.raises(AuthenticationFailure):
            await authenticate_admin(
                session,
                request,
                SimpleNamespace(email=USER.email, password="wrong-password"),
            )
    assert session.commit.await_count == 1
    assert any(item.__class__.__name__ == "AdminAuditLog" for item in session.add.call_args.args)


@pytest.mark.asyncio
async def test_current_admin_hashes_token_and_returns_safe_principal() -> None:
    db_session = AsyncMock()
    result = MagicMock()
    admin_session = SimpleNamespace(
        id=SESSION_ID,
        session_token_hash=session_token_hash("raw-token"),
    )
    result.first.return_value = (admin_session, USER, ROLE)
    db_session.execute.return_value = result
    principal = await find_current_admin(db_session, "raw-token")
    assert principal.id == ADMIN_ID
    assert principal.session_id == SESSION_ID
    assert principal.role_code == "owner"
    assert "raw-token" not in principal.__dict__


@pytest.mark.asyncio
async def test_openapi_auth_routes_are_registered(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    paths = response.json()["paths"]
    assert "/api/v1/admin/auth/login" in paths
    assert "/api/v1/admin/auth/me" in paths
    assert "/api/v1/admin/auth/logout" in paths
