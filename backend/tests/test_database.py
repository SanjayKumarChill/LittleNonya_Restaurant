from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.database import check_database_connection, get_database_url, get_db_session


def test_database_engine_configuration() -> None:
    from app.database import SessionLocal, engine

    assert engine.url.drivername == "postgresql+asyncpg"
    assert engine.pool.size() == settings_pool_size()
    assert SessionLocal.kw["expire_on_commit"] is False
    assert SessionLocal.kw["autoflush"] is False


def settings_pool_size() -> int:
    return Settings(
        DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@test.invalid:5432/testdb",
        _env_file=None,
    ).db_pool_size


def test_session_factory_creates_session() -> None:
    from app.database import SessionLocal

    session = SessionLocal()
    try:
        assert session.is_active
        assert session.bind is not None
    finally:
        # session was never used; close synchronously via underlying sync session
        session.sync_session.close()


@pytest.mark.asyncio
async def test_database_dependency_yields_and_closes_session() -> None:
    mock_session = AsyncMock()
    with patch("app.database.SessionLocal", return_value=mock_session):
        dep = get_db_session()
        session = await anext(dep)
        assert session is mock_session
        with pytest.raises(StopAsyncIteration):
            await anext(dep)
    mock_session.close.assert_awaited_once()
    mock_session.rollback.assert_not_awaited()


@pytest.mark.asyncio
async def test_database_dependency_rolls_back_on_error() -> None:
    mock_session = AsyncMock()
    with patch("app.database.SessionLocal", return_value=mock_session):
        dep = get_db_session()
        _ = await anext(dep)
        with pytest.raises(RuntimeError):
            await dep.athrow(RuntimeError("boom"))
    mock_session.rollback.assert_awaited_once()
    mock_session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_check_database_connection_success() -> None:
    mock_conn = AsyncMock()
    mock_conn.execute = AsyncMock(return_value=1)
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_conn
    mock_cm.__aexit__.return_value = None
    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_cm

    with patch("app.database.engine", mock_engine):
        ok = await check_database_connection()

    assert ok is True
    mock_conn.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_check_database_connection_failure() -> None:
    mock_engine = MagicMock()
    mock_engine.connect.side_effect = SQLAlchemyError("db down")

    with patch("app.database.engine", mock_engine):
        ok = await check_database_connection()

    assert ok is False


@pytest.mark.asyncio
async def test_db_health_endpoint_connected(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.health.check_database_connection", new=AsyncMock(return_value=True)):
        response = await client.get(f"{api_prefix}/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "connected"}


@pytest.mark.asyncio
async def test_db_health_endpoint_unavailable(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.health.check_database_connection", new=AsyncMock(return_value=False)):
        response = await client.get(f"{api_prefix}/health/db")
    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "disconnected"}


@pytest.mark.asyncio
async def test_db_health_endpoint_does_not_expose_credentials(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.health.check_database_connection", new=AsyncMock(return_value=False)):
        response = await client.get(f"{api_prefix}/health/db")
    body = response.text.lower()
    assert "postgresql" not in body
    assert "password" not in body
    assert "user:" not in body


def test_get_database_url_uses_settings() -> None:
    url = get_database_url()
    assert url.startswith("postgresql+asyncpg://")


def test_build_asyncpg_url_and_connect_args_for_supabase_and_sslmode() -> None:
    from app.database import build_asyncpg_url_and_connect_args

    clean, args = build_asyncpg_url_and_connect_args(
        "postgresql+asyncpg://postgres:pw@db.example.supabase.co:5432/postgres"
    )
    assert clean == "postgresql+asyncpg://postgres:pw@db.example.supabase.co:5432/postgres"
    assert args == {"ssl": "require"}

    clean_pooler, pooler_args = build_asyncpg_url_and_connect_args(
        "postgresql+asyncpg://postgres.ref:pw@aws-0-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require&channel_binding=require"
    )
    assert "sslmode" not in clean_pooler
    assert "channel_binding" not in clean_pooler
    assert pooler_args == {
        "ssl": "require",
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
    }

    clean_plain, plain_args = build_asyncpg_url_and_connect_args(
        "postgresql+asyncpg://user:pw@test.invalid:5432/testdb"
    )
    assert clean_plain == "postgresql+asyncpg://user:pw@test.invalid:5432/testdb"
    assert plain_args == {}
