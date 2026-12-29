"""Startup helpers for the temporary Grok Build test deployment.

These run only when the published host sets CURSOR_APP_ID, or when
RUN_STARTUP_MIGRATE=1 is set for a local same-origin check. Production
Alibaba Cloud deploys keep using alembic upgrade head and do not call this.
"""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.reference import Currency, Language
from app.models.restaurant import Restaurant

logger = get_logger(__name__)

BRANCH_CODE = "shanghai-cn"
BRANCH_NAME = "Little Nonya Shanghai"
ADDRESS_EN = "B1-12, Twin Lions Plaza, 399 Dong Changzhi Road, Hongkou District, Shanghai, China"
PHONE = "+86 19821673197"
EMAIL = "yorkyork9898@163.com"


def published_host() -> bool:
    return bool((os.environ.get("CURSOR_APP_ID") or "").strip())


def should_prepare_database() -> bool:
    return published_host() or (os.environ.get("RUN_STARTUP_MIGRATE") or "").strip() == "1"


def run_migrations() -> None:
    import subprocess
    import sys

    backend_dir = Path(__file__).resolve().parents[2]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_dir,
        check=True,
    )
    logger.info("Database migrations are at head")


async def seed_minimum_records(session: AsyncSession) -> None:
    await session.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
    languages = set((await session.execute(select(Language.language_code))).scalars().all())
    for code, name in (("en", "English"), ("zh-Hans", "Simplified Chinese")):
        if code not in languages:
            session.add(Language(language_code=code, display_name=name, is_active=True))
    currencies = set((await session.execute(select(Currency.currency_code))).scalars().all())
    for code, name, digits in (("CNY", "Chinese Yuan", 2), ("SGD", "Singapore Dollar", 2)):
        if code not in currencies:
            session.add(Currency(currency_code=code, currency_name=name, minor_unit_digits=digits, is_active=True))
    await session.flush()

    existing = (
        await session.execute(select(Restaurant).where(Restaurant.deleted_at.is_(None)))
    ).scalars().first()
    if existing is None:
        session.add(
            Restaurant(
                branch_name=BRANCH_NAME,
                branch_code=BRANCH_CODE,
                country_code="CN",
                city="Shanghai",
                address=ADDRESS_EN,
                phone=PHONE,
                email=EMAIL,
                currency_code="CNY",
                timezone_name="Asia/Shanghai",
                is_active=True,
            )
        )
        logger.info("Seeded the Shanghai branch from the address already on the site")
    await session.commit()
