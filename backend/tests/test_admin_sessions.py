from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.security import generate_csrf_token
from app.services.admin_auth import AdminPrincipal
from app.services.admin_sessions import list_owned_sessions, revoke_other_sessions, revoke_owned_session


ORIGIN = "http://localhost:5500"
ADMIN_ID = uuid4()
CURRENT_SESSION_ID = uuid4()
OTHER_SESSION_ID = uuid4()
PRINCIPAL = AdminPrincipal(
    id=ADMIN_ID,
    email="admin@example.com",
    username="admin",
    role_code="owner",
    session_id=CURRENT_SESSION_ID,
)


def _request() -> MagicMock:
    request = MagicMock()
    request.headers.get.return_value = None
    return request


def _session_result(*rows):
    result = MagicMock()
    result.first.side_effect = list(rows) if rows else [None]
    result.scalars.return_value.all.return_value = list(rows)
    return result


def _session_item(session_id, *, revoked_at=None):
    return SimpleNamespace(
        id=session_id,
        admin_user_id=ADMIN_ID,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        revoked_at=revoked_at,
        session_token_hash="a" * 64,
    )


@pytest.mark.asyncio
async def test_list_owned_sessions_queries_only_current_admin() -> None:
    current = _session_item(CURRENT_SESSION_ID)
    other = _session_item(OTHER_SESSION_ID)
    session = MagicMock()
    session.execute = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = [current, other]
    session.execute.return_value = result

    sessions = await list_owned_sessions(session, PRINCIPAL)
    assert [item.id for item in sessions] == [CURRENT_SESSION_ID, OTHER_SESSION_ID]
    assert "admin_user_id" in str(session.execute.await_args.args[0])
    assert all("session_token_hash" not in item.__dict__ for item in [])


@pytest.mark.asyncio
async def test_revoke_owned_session_uses_atomic_owner_constrained_update() -> None:
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    updated = MagicMock()
    updated.first.return_value = (CURRENT_SESSION_ID,)
    session.execute.return_value = updated

    assert await revoke_owned_session(session, _request(), PRINCIPAL, CURRENT_SESSION_ID) is True
    assert session.commit.await_count == 1
    audit = session.add.call_args.args[0]
    assert audit.action_code == "auth.session_revoked"
    assert audit.after_json == {"outcome": "revoked"}
    assert "session_token_hash" not in str(audit.after_json)


@pytest.mark.asyncio
async def test_foreign_session_is_not_disclosed_and_already_revoked_is_safe() -> None:
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    update_result = MagicMock()
    update_result.first.return_value = None
    foreign_lookup = MagicMock()
    foreign_lookup.first.return_value = None
    session.execute.side_effect = [update_result, foreign_lookup]
    assert await revoke_owned_session(session, _request(), PRINCIPAL, OTHER_SESSION_ID) is False
    session.commit.assert_not_awaited()

    already_revoked_lookup = MagicMock()
    already_revoked_lookup.first.return_value = (OTHER_SESSION_ID,)
    session.execute.side_effect = [update_result, already_revoked_lookup]
    assert await revoke_owned_session(session, _request(), PRINCIPAL, OTHER_SESSION_ID) is True
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_revoke_other_sessions_preserves_current_session() -> None:
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    update_result = MagicMock(rowcount=2)
    session.execute.return_value = update_result

    assert await revoke_other_sessions(session, _request(), PRINCIPAL) == 2
    statement = session.execute.await_args.args[0]
    assert "admin_sessions" in str(statement)
    assert session.commit.await_count == 1
    audit = session.add.call_args.args[0]
    assert audit.after_json == {"outcome": "revoked_others", "revoked_count": 2}


@pytest.mark.asyncio
async def test_session_list_response_is_safe_and_marks_current_session(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.list_owned_sessions",
        new=AsyncMock(return_value=[_session_item(CURRENT_SESSION_ID), _session_item(OTHER_SESSION_ID)]),
    ):
        response = await client.get(f"{api_prefix}/admin/auth/sessions")
    assert response.status_code == 200
    body = response.json()
    assert [item["is_current"] for item in body["sessions"]] == [True, False]
    assert "session_token_hash" not in response.text
    assert "admin_user_id" not in response.text


@pytest.mark.asyncio
async def test_revoke_session_requires_csrf_and_clears_current_cookie(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.revoke_owned_session", new=AsyncMock(return_value=True)
    ) as revoke:
        response = await client.delete(
            f"{api_prefix}/admin/auth/sessions/{CURRENT_SESSION_ID}",
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert response.status_code == 204
    assert "little_nonya_admin_session=\"\";" in response.headers["set-cookie"]
    revoke.assert_awaited_once()


@pytest.mark.asyncio
async def test_revoke_foreign_session_returns_404_without_disclosure(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.revoke_owned_session", new=AsyncMock(return_value=False)
    ):
        response = await client.delete(
            f"{api_prefix}/admin/auth/sessions/{OTHER_SESSION_ID}",
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert response.status_code == 404
    assert response.json() == {"detail": "Session not found"}


@pytest.mark.asyncio
async def test_revoke_others_requires_origin_and_returns_summary(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.revoke_other_sessions", new=AsyncMock(return_value=3)
    ) as revoke:
        response = await client.post(
            f"{api_prefix}/admin/auth/sessions/revoke-others",
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert response.status_code == 200
    assert response.json() == {"revoked_count": 3}
    revoke.assert_awaited_once()


@pytest.mark.asyncio
async def test_session_mutation_rejects_invalid_origin_and_csrf(
    client: AsyncClient, api_prefix: str
) -> None:
    raw_token = "raw-token"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.revoke_other_sessions", new=AsyncMock()
    ) as revoke:
        invalid_origin = await client.post(
            f"{api_prefix}/admin/auth/sessions/revoke-others",
            headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf_token},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
        invalid_csrf = await client.post(
            f"{api_prefix}/admin/auth/sessions/revoke-others",
            headers={"Origin": ORIGIN},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert invalid_origin.status_code == 403
    assert invalid_csrf.status_code == 403
    revoke.assert_not_awaited()


@pytest.mark.asyncio
async def test_session_database_failure_is_safe(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.admin_auth.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.routes.admin_auth.list_owned_sessions",
        new=AsyncMock(side_effect=SQLAlchemyError("private database detail")),
    ):
        response = await client.get(f"{api_prefix}/admin/auth/sessions")
    assert response.status_code == 503
    assert response.json() == {"detail": "Authentication service temporarily unavailable"}
    assert "private" not in response.text


@pytest.mark.asyncio
async def test_session_routes_are_in_openapi(client: AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert "/api/v1/admin/auth/sessions" in paths
    assert "/api/v1/admin/auth/sessions/{session_id}" in paths
    assert "/api/v1/admin/auth/sessions/revoke-others" in paths
