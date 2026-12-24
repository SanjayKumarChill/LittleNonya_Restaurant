import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings, settings
from app.main import API_PREFIX, app, create_app

TEST_DATABASE_URL = "postgresql+asyncpg://USER:PASSWORD@test.invalid:5432/testdb?sslmode=require"


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        APP_NAME="Little Nonya API",
        APP_ENV="test",
        APP_VERSION="1.0.0",
        DATABASE_URL=TEST_DATABASE_URL,
        CORS_ORIGINS="http://localhost:8000,http://127.0.0.1:8000,http://localhost:5500,http://127.0.0.1:5500",
        LOG_LEVEL="INFO",
    )


@pytest.fixture
def test_app(test_settings: Settings):
    # Ensure app uses deterministic test settings during lifespan validation.
    original = {
        "app_name": settings.app_name,
        "app_env": settings.app_env,
        "app_version": settings.app_version,
        "database_url": settings.database_url,
        "cors_origins": settings.cors_origins,
        "log_level": settings.log_level,
    }
    settings.app_name = test_settings.app_name
    settings.app_env = test_settings.app_env
    settings.app_version = test_settings.app_version
    settings.database_url = test_settings.database_url
    settings.cors_origins = test_settings.cors_origins
    settings.log_level = test_settings.log_level
    try:
        yield create_app()
    finally:
        for key, value in original.items():
            setattr(settings, key, value)


@pytest.fixture
async def client(test_app):
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


@pytest.fixture
def api_prefix() -> str:
    return API_PREFIX
