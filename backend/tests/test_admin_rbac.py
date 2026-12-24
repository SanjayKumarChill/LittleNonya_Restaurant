from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from app.services.admin_auth import AdminPrincipal
from app.services.admin_rbac import (
    require_all_permissions,
    require_any_permission,
    require_permission,
    resolve_effective_permissions,
)


PRINCIPAL = AdminPrincipal(
    id="00000000-0000-0000-0000-000000000001",
    email="admin@example.com",
    username="admin",
    role_code="owner",
    session_id="00000000-0000-0000-0000-000000000002",
)


def _request() -> MagicMock:
    request = MagicMock()
    request.headers.get.return_value = None
    return request


def _session_with_permissions(*codes: str) -> MagicMock:
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    result = MagicMock()
    result.all.return_value = [(code,) for code in codes]
    session.execute.return_value = result
    return session


@pytest.mark.asyncio
async def test_effective_permissions_are_resolved_from_active_rbac_join() -> None:
    session = _session_with_permissions("menu.read", "menu.read", "restaurant.read")
    permissions = await resolve_effective_permissions(session, PRINCIPAL.id)
    assert permissions == {"menu.read", "restaurant.read"}
    query = session.execute.await_args.args[0]
    assert "admin_role_permissions" in str(query)
    assert "admin_permissions" in str(query)


@pytest.mark.asyncio
async def test_required_permission_allows_assigned_permission() -> None:
    dependency = require_permission("menu.write")
    result = await dependency(_request(), PRINCIPAL, _session_with_permissions("menu.write"))
    assert result is PRINCIPAL


@pytest.mark.asyncio
async def test_required_permission_denies_missing_permission_and_audits_safely() -> None:
    session = _session_with_permissions("menu.read")
    dependency = require_permission("menu.write")
    with pytest.raises(HTTPException) as exc_info:
        await dependency(_request(), PRINCIPAL, session)
    assert exc_info.value.status_code == 403
    audit = session.add.call_args.args[0]
    assert audit.action_code == "auth.authorization_denied"
    assert audit.after_json == {"outcome": "denied", "permissions": ["menu.write"]}


@pytest.mark.asyncio
async def test_any_and_all_permission_policies() -> None:
    session = _session_with_permissions("menu.read", "restaurant.read")
    assert await require_any_permission("menu.write", "menu.read")(_request(), PRINCIPAL, session) is PRINCIPAL
    assert await require_all_permissions("menu.read", "restaurant.read")(_request(), PRINCIPAL, session) is PRINCIPAL

    with pytest.raises(HTTPException) as exc_info:
        await require_all_permissions("menu.read", "menu.write")(_request(), PRINCIPAL, session)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_rbac_database_failure_is_safe() -> None:
    session = MagicMock()
    session.execute = AsyncMock(side_effect=SQLAlchemyError("private database detail"))
    dependency = require_permission("menu.read")
    with pytest.raises(HTTPException) as exc_info:
        await dependency(_request(), PRINCIPAL, session)
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail == "Authorization service temporarily unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["inactive administrator", "missing role", "inactive role", "missing assignment", "inactive permission"])
async def test_missing_or_inactive_rbac_state_fails_closed(state: str) -> None:
    session = _session_with_permissions()
    dependency = require_permission("menu.write")
    with pytest.raises(HTTPException) as exc_info:
        await dependency(_request(), PRINCIPAL, session)
    assert exc_info.value.status_code == 403
    assert state


@pytest.mark.asyncio
async def test_permission_changes_are_reflected_on_subsequent_requests() -> None:
    session = _session_with_permissions("menu.read")
    dependency = require_permission("menu.write")
    with pytest.raises(HTTPException):
        await dependency(_request(), PRINCIPAL, session)

    result = MagicMock()
    result.all.return_value = [("menu.write",)]
    session.execute.return_value = result
    assert await dependency(_request(), PRINCIPAL, session) is PRINCIPAL


def test_empty_permission_policies_are_rejected() -> None:
    with pytest.raises(ValueError):
        require_permission("")
    with pytest.raises(ValueError):
        require_any_permission()
