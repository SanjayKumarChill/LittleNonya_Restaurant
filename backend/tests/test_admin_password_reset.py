from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import session_token_hash
from app.schemas.admin_password_reset import AdminPasswordForgotRequest, AdminPasswordResetRequest
from app.services.admin_password_reset import (
    PasswordResetRejected,
    build_password_reset_url,
    request_password_reset,
    reset_admin_password,
)
from app.services.email import EmailDeliveryResult, NullEmailProvider
from app.services.admin_auth import AdminPrincipal


ORIGIN = "http://localhost:5500"
ADMIN_ID = uuid4()
OTHER_ADMIN_ID = uuid4()
SESSION_ID = uuid4()
RAW_TOKEN = "reset-token-value"
PRINCIPAL = AdminPrincipal(
    id=ADMIN_ID,
    email="admin@example.com",
    username="admin",
    role_code="owner",
    session_id=SESSION_ID,
)
FORGOT = AdminPasswordForgotRequest(email="ADMIN@EXAMPLE.COM")
RESET = AdminPasswordResetRequest(
    token=RAW_TOKEN,
    new_password="new-password-123",
    new_password_confirmation="new-password-123",
)


def _request() -> MagicMock:
    request = MagicMock()
    request.client.host = "127.0.0.1"
    request.headers.get.return_value = None
    return request


def _user(*, active: bool = True, password_hash: str = "$argon2id$old") -> SimpleNamespace:
    return SimpleNamespace(id=ADMIN_ID, email="admin@example.com", is_active=active, password_hash=password_hash)


def _token() -> SimpleNamespace:
    return SimpleNamespace(id=uuid4(), admin_user_id=ADMIN_ID, token_hash=session_token_hash(RAW_TOKEN))


@pytest.mark.asyncio
async def test_forgot_existing_admin_stores_only_hash_and_revokes_previous_tokens() -> None:
    result = MagicMock()
    result.scalar_one_or_none.return_value = _user()
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[result, MagicMock()])
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    provider = AsyncMock()
    provider.send_password_reset.return_value = EmailDeliveryResult(sent=False)

    await request_password_reset(session, _request(), FORGOT, provider)
    stored = next(item for item in session.add.call_args_list if item.args[0].__class__.__name__ == "AdminPasswordResetToken")
    reset_token = stored.args[0]
    assert reset_token.token_hash != RAW_TOKEN
    assert len(reset_token.token_hash) == 64
    assert reset_token.expires_at > reset_token.created_at
    provider.send_password_reset.assert_awaited_once()
    recipient, reset_url = provider.send_password_reset.await_args.args
    assert recipient == "admin@example.com"
    assert "#token=" in reset_url
    assert "?token=" not in reset_url
    audit = session.add.call_args_list[-1].args[0]
    assert audit.after_json == {"outcome": "accepted"}
    assert audit.admin_user_id is None
    assert "admin@example.com" not in str(audit.after_json)


@pytest.mark.asyncio
async def test_forgot_unknown_admin_is_generic_and_does_not_send_email() -> None:
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    provider = AsyncMock()

    await request_password_reset(session, _request(), FORGOT, provider)
    provider.send_password_reset.assert_not_awaited()
    assert session.commit.await_count == 1
    audit = session.add.call_args.args[0]
    assert audit.admin_user_id is None
    assert audit.after_json == {"outcome": "accepted"}


@pytest.mark.asyncio
async def test_null_email_provider_sends_nothing() -> None:
    result = await NullEmailProvider().send_password_reset("admin@example.com", "https://example.test#token=never-log")
    assert result.sent is False


@pytest.mark.asyncio
async def test_successful_reset_consumes_token_changes_password_and_revokes_only_own_sessions() -> None:
    token = _token()
    row_result = MagicMock()
    row_result.first.return_value = (token, _user())
    consumed_result = MagicMock()
    consumed_result.first.return_value = (token.id,)
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[row_result, consumed_result, MagicMock(), MagicMock()])
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    with patch("app.services.admin_password_reset.verify_password", return_value=False), patch(
        "app.services.admin_password_reset.hash_password", return_value="$argon2id$new"
    ):
        await reset_admin_password(session, _request(), RESET)
    assert session.execute.await_count == 4
    assert session.commit.await_count == 1
    statements = [call.args[0] for call in session.execute.await_args_list]
    assert "FOR UPDATE" in str(statements[0].compile(dialect=postgresql.dialect())).upper()
    assert all(OTHER_ADMIN_ID.hex not in str(statement) for statement in statements)
    audit = session.add.call_args.args[0]
    assert audit.action_code == "auth.password_reset_completed"
    assert audit.after_json == {"outcome": "success"}
    assert RAW_TOKEN not in str(audit.after_json)


@pytest.mark.asyncio
async def test_invalid_expired_used_revoked_and_inactive_tokens_are_generic() -> None:
    for _ in range(4):
        result = MagicMock()
        result.first.return_value = None
        session = MagicMock()
        session.execute = AsyncMock(return_value=result)
        session.commit = AsyncMock()
        with pytest.raises(PasswordResetRejected):
            await reset_admin_password(session, _request(), RESET)
        audit = session.add.call_args.args[0]
        assert audit.admin_user_id is None
        assert audit.after_json == {"outcome": "failure"}


@pytest.mark.asyncio
async def test_password_reuse_is_rejected_without_consuming_token() -> None:
    row_result = MagicMock()
    row_result.first.return_value = (_token(), _user())
    session = MagicMock()
    session.execute = AsyncMock(return_value=row_result)
    session.commit = AsyncMock()
    with patch("app.services.admin_password_reset.verify_password", return_value=True):
        with pytest.raises(PasswordResetRejected):
            await reset_admin_password(session, _request(), RESET)
    assert session.execute.await_count == 1
    assert session.commit.await_count == 1


@pytest.mark.asyncio
async def test_reset_rolls_back_when_any_transaction_step_fails() -> None:
    row_result = MagicMock()
    row_result.first.return_value = (_token(), _user())
    session = MagicMock()
    session.execute = AsyncMock(side_effect=[row_result, SQLAlchemyError("private database detail")])
    session.rollback = AsyncMock()
    with patch("app.services.admin_password_reset.verify_password", return_value=False), patch(
        "app.services.admin_password_reset.hash_password", return_value="$argon2id$new"
    ):
        with pytest.raises(SQLAlchemyError):
            await reset_admin_password(session, _request(), RESET)
    session.rollback.assert_awaited_once()
    session.commit.assert_not_called()


def test_reset_url_uses_fragment() -> None:
    url = build_password_reset_url(RAW_TOKEN)
    assert "#token=" in url
    assert "?token=" not in url
    assert RAW_TOKEN in url


def test_reset_schema_rejects_mismatch_and_short_password() -> None:
    with pytest.raises(ValueError):
        AdminPasswordResetRequest(token=RAW_TOKEN, new_password="short", new_password_confirmation="short")
    with pytest.raises(ValueError):
        AdminPasswordResetRequest(token=RAW_TOKEN, new_password="new-password-123", new_password_confirmation="different-password")


@pytest.mark.asyncio
async def test_forgot_route_has_same_public_response_shape(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.admin_auth.request_password_reset", new=AsyncMock()):
        first = await client.post(
            f"{api_prefix}/admin/auth/password/forgot",
            json={"email": "known@example.com"},
            headers={"Origin": ORIGIN},
        )
        second = await client.post(
            f"{api_prefix}/admin/auth/password/forgot",
            json={"email": "unknown@example.com"},
            headers={"Origin": ORIGIN},
        )
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert "known@example.com" not in first.text
    assert "unknown@example.com" not in second.text


@pytest.mark.asyncio
async def test_reset_route_success_clears_cookies_and_hides_token(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.admin_auth.reset_admin_password", new=AsyncMock()):
        response = await client.post(
            f"{api_prefix}/admin/auth/password/reset",
            json={
                "token": RAW_TOKEN,
                "new_password": "new-password-123",
                "new_password_confirmation": "new-password-123",
            },
            headers={"Origin": ORIGIN},
            cookies={"little_nonya_admin_session": "old-session", "little_nonya_admin_csrf": "old-csrf"},
        )
    assert response.status_code == 200
    assert RAW_TOKEN not in response.text
    assert "little_nonya_admin_session=\"\";" in response.headers["set-cookie"]


@pytest.mark.asyncio
async def test_reset_route_rejects_invalid_origin(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.admin_auth.reset_admin_password", new=AsyncMock()) as reset:
        response = await client.post(
            f"{api_prefix}/admin/auth/password/reset",
            json={
                "token": RAW_TOKEN,
                "new_password": "new-password-123",
                "new_password_confirmation": "new-password-123",
            },
            headers={"Origin": "https://evil.example"},
        )
    assert response.status_code == 403
    reset.assert_not_awaited()


@pytest.mark.asyncio
async def test_reset_routes_are_in_openapi(client: AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert "/api/v1/admin/auth/password/forgot" in paths
    assert "/api/v1/admin/auth/password/reset" in paths
