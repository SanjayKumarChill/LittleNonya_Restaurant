"""Alembic environment configuration for async SQLAlchemy."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import settings
from app.database import build_asyncpg_url_and_connect_args
from app.models import Base
import app.models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

CLEAN_DATABASE_URL, ASYNCPG_CONNECT_ARGS = build_asyncpg_url_and_connect_args(settings.database_url)
config.set_main_option("sqlalchemy.url", CLEAN_DATABASE_URL.replace("%", "%%"))


def configure_context(**kwargs) -> None:
    """Configure Alembic for the application's public-schema metadata only."""
    context.configure(
        target_metadata=target_metadata,
        compare_type=True,
        include_schemas=False,
        version_table_schema="public",
        **kwargs,
    )


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    configure_context(
        url=url,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    configure_context(connection=connection)

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = create_async_engine(
        CLEAN_DATABASE_URL,
        connect_args=ASYNCPG_CONNECT_ARGS,
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations() -> None:
    if context.is_offline_mode():
        run_migrations_offline()
    else:
        asyncio.run(run_migrations_online())


run_migrations()
