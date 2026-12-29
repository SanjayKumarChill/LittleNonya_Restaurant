from collections.abc import AsyncGenerator
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def build_asyncpg_url_and_connect_args(raw_url: str) -> tuple[str, dict[str, Any]]:
    """Translate libpq-style SSL params for asyncpg against plain PostgreSQL."""
    parsed = urlsplit(raw_url)
    query = parse_qs(parsed.query, keep_blank_values=True)
    connect_args: dict[str, Any] = {}

    sslmode_values = query.pop("sslmode", [])
    query.pop("channel_binding", None)
    sslmode = sslmode_values[0].strip().lower() if sslmode_values else ""
    host = (parsed.hostname or "").lower()

    if sslmode in {"require", "verify-ca", "verify-full"}:
        connect_args["ssl"] = "require"
    elif "ssl" not in query and (settings_ssl_required()):
        connect_args["ssl"] = "require"

    # Transaction poolers (PgBouncer) require disabling prepared statement caches.
    published = bool((__import__("os").environ.get("CURSOR_APP_ID") or "").strip())
    if parsed.port == 6543 or settings_disable_statement_cache() or published:
        connect_args["statement_cache_size"] = 0
        connect_args["prepared_statement_cache_size"] = 0

    clean_query = urlencode(query, doseq=True)
    clean_url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, clean_query, parsed.fragment))
    return clean_url, connect_args


def settings_ssl_required() -> bool:
    return bool(getattr(settings, "database_ssl_require", False))


def settings_disable_statement_cache() -> bool:
    return bool(getattr(settings, "db_disable_statement_cache", False))


def get_database_url() -> str:
    return settings.database_url


def create_engine() -> AsyncEngine:
    clean_url, connect_args = build_asyncpg_url_and_connect_args(settings.database_url)
    return create_async_engine(
        clean_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
    )


engine: AsyncEngine = create_engine()
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    session = SessionLocal()
    try:
        yield session
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def check_database_connection() -> bool:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, OSError) as exc:
        logger.warning("Database health check failed: %s", exc.__class__.__name__)
        return False
    except Exception:
        logger.warning("Database health check failed: unexpected error")
        return False


async def dispose_engine() -> None:
    await engine.dispose()
