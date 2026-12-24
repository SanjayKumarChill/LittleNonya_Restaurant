from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import generate_csrf_token, hash_password, verify_password
from app.schemas.admin_password import AdminPasswordChangeRequest
from app.services.admin_auth import AdminPrincipal
from app.services.admin_password import PasswordChangeRejected, change_admin_password


ORIGIN = "http://localhost:5500"
ADMIN_ID = uuid4()
CURRENT_SESSION_ID = uuid4()
PRINCIPAL = AdminPrincipal(
    id=ADMIN_ID,
    email="admin@example.com",
    username="admin",
    role_code="owner",
    session_id=CURRENT_SESSION_ID,
)
PAYLOAD = AdminPasswordChangeRequest(
    current_password="old-password",
    new_password="new-password-123",
    new_password_confirmation="new-password-123",
)


def _request() -> MagicMock:
    request = MagicMock()
    request.client.host = "127.0.0.1"
    request.headers.get.return_value = None
    return request


def _user(password_hash: str = "old-hash") -> SimpleNamespace:
    return SimpleNamespace(id=ADMIN_ID, password_hash=password_hash, is_active=True)


@pytest.mark.asyncio
async def test_successful_password_change_updates_only_user_and_revokes_own_sessions() -> None:
    user_result = MagicMock()
    user_result.scalar_one_or_none.return_value = _user()
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[user_result, MagicMock(), MagicMock()])
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    with patch("app.services.admin_password.verify_password", side_effect=[True, False]), patch(
        "app.services.admin_password.hash_password", return_value="$argon2id$new-hash"
    ):
        await change_admin_password(session, _request(), PRINCIPAL, PAYLOAD)
    assert session.execute.await_count == 3
    assert session.flush.await_count == 1
    assert session.commit.await_count == 1
    audit = session.add.call_args.args[0]
    assert audit.action_code == "auth.password_changed"
    assert audit.after_json == {"outcome": "success"}
    assert "password" not in str(audit.after_json).lower()


@pytest.mark.asyncio
async def test_incorrect_current_password_is_rejected_without_updates() -> None:
    result = MagicMock()
    result.scalar_one_or_none.return_value = _user()
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)
    with patch("app.services.admin_password.verify_password", return_value=False):
        with pytest.raises(PasswordChangeRejected):
            await change_admin_password(session, _request(), PRINCIPAL, PAYLOAD)
    assert session.execute.await_count == 1
    session.commit.assert_not_called()


@pytest.mark.asyncio
async def test_password_reuse_is_rejected() -> None:
    result = MagicMock()
    result.scalar_one_or_none.return_value = _user()
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)
    with patch("app.services.admin_password.verify_password", side_effect=[True, True]):
        with pytest.raises(PasswordChangeRejected):
            await change_admin_password(session, _request(), PRINCIPAL, PAYLOAD)
    assert session.execute.await_count == 1


@pytest.mark.asyncio
async def test_transaction_rolls_back_on_database_failure() -> None:
    result = MagicMock()
    result.scalar_one_or_none.return_value = _user()
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[result, SQLAlchemyError("private database detail")])
    session.rollback = AsyncMock()
    with patch("app.services.admin_password.verify_password", side_effect=[True, False]), patch(
        "app.services.admin_password.hash_password", return_value="$argon2id$new-hash"
    ):
        with pytest.raises(SQLAlchemyError):
            await change_admin_password(session, _request(), PRINCIPAL, PAYLOAD)
    session.rollback.assert_awaited_once()
    session.commit.assert_not_called()


def test_password_policy_does_not_trim_and_enforces_length() -> None:
    with pytest.raises(ValueError):
        AdminPasswordChangeRequest(
            current_password="old-password",
            new_password="short",
            new_password_confirmation="short",
        )
    with pytest.raises(ValueError):
        AdminPasswordChangeRequest(
            current_password="old-password",
            new_password="new-password-123",
            new_password_confirmation="new-password-124",
        )
    preserved = AdminPasswordChangeRequest(
        current_password="old-password",
        new_password=" new-password-123",
        new_password_confirmation=" new-password-123",
    )
    assert preserved.new_password.startswith(" ")


def test_new_argon2id_password_replaces_old_password_semantics() -> None:
    old_hash = hash_password("old-password")
    new_hash = hash_password("new-password-123")
    assert verify_password("old-password", old_hash)
    assert verify_password("new-password-123", new_hash)
    assert not verify_password("old-password", new_hash)


@pytest.mark.asyncio
async def test_route_changes_password_clears_both_cookies(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.change_admin_password", new=AsyncMock()
    ) as change:
        response = await client.post(
            f"{api_prefix}/admin/auth/password/change",
            json={
                "current_password": "old-password",
                "new_password": "new-password-123",
                "new_password_confirmation": "new-password-123",
            },
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert response.status_code == 200
    assert response.json() == {"message": "Password changed; please sign in again"}
    assert "old-password" not in response.text
    assert "new-password-123" not in response.text
    assert "little_nonya_admin_session=\"\";" in response.headers["set-cookie"]
    change.assert_awaited_once()


@pytest.mark.asyncio
async def test_route_rejects_invalid_origin_and_csrf(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.change_admin_password", new=AsyncMock()
    ) as change:
        invalid_origin = await client.post(
            f"{api_prefix}/admin/auth/password/change",
            json={"current_password": "old-password", "new_password": "new-password-123", "new_password_confirmation": "new-password-123"},
            headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
        invalid_csrf = await client.post(
            f"{api_prefix}/admin/auth/password/change",
            json={"current_password": "old-password", "new_password": "new-password-123", "new_password_confirmation": "new-password-123"},
            headers={"Origin": ORIGIN},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert invalid_origin.status_code == 403
    assert invalid_csrf.status_code == 403
    change.assert_not_awaited()


@pytest.mark.asyncio
async def test_route_handles_rejected_password_safely(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.change_admin_password", new=AsyncMock(side_effect=PasswordChangeRejected())
    ):
        response = await client.post(
            f"{api_prefix}/admin/auth/password/change",
            json={"current_password": "wrong", "new_password": "new-password-123", "new_password_confirmation": "new-password-123"},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert response.status_code == 400
    assert "wrong" not in response.text
    assert "new-password-123" not in response.text


@pytest.mark.asyncio
async def test_unauthenticated_request_is_rejected(client: AsyncClient, api_prefix: str) -> None:
    with patch(
        "app.routes.admin_auth.get_current_admin",
        new=AsyncMock(side_effect=HTTPException(status_code=401, detail="Authentication required")),
    ):
        response = await client.post(
            f"{api_prefix}/admin/auth/password/change",
            json={"current_password": "old-password", "new_password": "new-password-123", "new_password_confirmation": "new-password-123"},
        )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_password_change_route_is_in_openapi(client: AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert "/api/v1/admin/auth/password/change" in paths
