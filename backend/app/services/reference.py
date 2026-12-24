from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import Currency, Language


async def list_active_languages(session: AsyncSession) -> list[Language]:
    result = await session.execute(
        select(Language)
        .where(Language.is_active.is_(True))
        .order_by(Language.display_name, Language.language_code)
    )
    return list(result.scalars().all())


async def list_active_currencies(session: AsyncSession) -> list[Currency]:
    result = await session.execute(
        select(Currency)
        .where(Currency.is_active.is_(True))
        .order_by(Currency.currency_code)
    )
    return list(result.scalars().all())
