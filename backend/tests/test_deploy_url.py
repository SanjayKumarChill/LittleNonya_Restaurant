from app.core.config import Settings


def test_database_url_accepts_hosted_postgres_schemes() -> None:
    settings = Settings(
        DATABASE_URL="postgres://user:pass@db.example:5432/little_nonya",
        _env_file=None,
    )
    assert settings.database_url.startswith("postgresql+asyncpg://")
    settings = Settings(
        DATABASE_URL="postgresql://user:pass@db.example:5432/little_nonya",
        _env_file=None,
    )
    assert settings.database_url.startswith("postgresql+asyncpg://")
