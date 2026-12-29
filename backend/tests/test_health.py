from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from app.core.config import Settings, settings
from app.main import app


@pytest.mark.asyncio
async def test_app_initialization() -> None:
    assert app.title == "Little Nonya API"
    assert app.version == "1.0.0"


@pytest.mark.asyncio
async def test_health_endpoint_returns_200(client: AsyncClient, api_prefix: str) -> None:
    response = await client.get(f"{api_prefix}/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_health_response_payload(client: AsyncClient, api_prefix: str) -> None:
    response = await client.get(f"{api_prefix}/health")
    assert response.json() == {
        "status": "healthy",
        "service": "little-nonya-api",
        "version": "1.0.0",
    }


@pytest.mark.asyncio
async def test_health_endpoint_does_not_require_database(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.database.check_database_connection", new=AsyncMock(side_effect=AssertionError("db should not be called"))):
        response = await client.get(f"{api_prefix}/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_api_metadata(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    body = response.json()
    assert body["info"]["title"] == "Little Nonya API"
    assert body["info"]["version"] == "1.0.0"
    assert "/api/v1/health" in body["paths"]
    assert "/api/v1/health/db" in body["paths"]


@pytest.mark.asyncio
async def test_cors_allows_configured_origin(client: AsyncClient, api_prefix: str) -> None:
    response = await client.get(
        f"{api_prefix}/health",
        headers={"Origin": "http://localhost:5500"},
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5500"


@pytest.mark.asyncio
async def test_cors_rejects_unconfigured_origin(client: AsyncClient, api_prefix: str) -> None:
    response = await client.get(
        f"{api_prefix}/health",
        headers={"Origin": "http://evil.example.com"},
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_environment_configuration_defaults() -> None:
    config = Settings(
        DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@test.invalid:5432/testdb",
        _env_file=None,
    )
    assert config.app_name == "Little Nonya API"
    assert config.app_version == "1.0.0"
    assert config.app_env == "development"
    assert config.log_level == "INFO"
    assert config.database_url.startswith("postgresql+asyncpg://")
    assert "http://localhost:5500" in config.cors_origins_list


def test_database_url_validation() -> None:
    converted = Settings(DATABASE_URL="postgresql://user:pass@test.invalid/db", _env_file=None)
    assert converted.database_url.startswith("postgresql+asyncpg://")
    with pytest.raises(ValueError):
        Settings(DATABASE_URL="mysql://user:pass@test.invalid/db", _env_file=None)


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError):
        Settings(_env_file=None)


def test_production_configuration_validation() -> None:
    config = Settings(
        APP_ENV="production",
        DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@test.invalid:5432/testdb",
        CORS_ORIGINS="http://localhost:5500",
        LOG_LEVEL="DEBUG",
        _env_file=None,
    )
    with pytest.raises(ValueError):
        config.validate_for_environment()


def test_production_configuration_accepts_safe_values() -> None:
    config = Settings(
        APP_ENV="production",
        DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@db.example.com:5432/little_nonya",
        CORS_ORIGINS="https://little-nonya.example.com",
        ADMIN_COOKIE_SECURE=True,
        ADMIN_ALLOWED_ORIGINS="https://little-nonya.example.com",
        ADMIN_PASSWORD_RESET_FRONTEND_URL="https://little-nonya.example.com/admin/reset-password",
        ADMIN_EMAIL="owner@example.com",
        SMTP_HOST="smtpdm.aliyun.com",
        SMTP_FROM="noreply@example.com",
        LOG_LEVEL="INFO",
        _env_file=None,
    )
    config.validate_for_environment()


def test_settings_module_loaded() -> None:
    assert settings.app_name
    assert settings.app_version
