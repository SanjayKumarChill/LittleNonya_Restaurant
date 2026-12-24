from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.restaurant import Restaurant, RestaurantOpeningHours


def public_restaurant_query():
    return select(Restaurant).where(
        Restaurant.is_active.is_(True),
        Restaurant.deleted_at.is_(None),
    )


async def list_public_restaurants(
    session: AsyncSession,
    *,
    limit: int,
    offset: int,
) -> list[Restaurant]:
    result = await session.execute(
        public_restaurant_query()
        .order_by(Restaurant.branch_name, Restaurant.id)
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())


async def get_public_restaurant(
    session: AsyncSession,
    restaurant_id: UUID,
) -> Restaurant | None:
    result = await session.execute(
        public_restaurant_query().where(Restaurant.id == restaurant_id)
    )
    return result.scalar_one_or_none()


async def list_public_opening_hours(
    session: AsyncSession,
    restaurant_id: UUID,
) -> list[RestaurantOpeningHours]:
    result = await session.execute(
        select(RestaurantOpeningHours)
        .where(RestaurantOpeningHours.restaurant_id == restaurant_id)
        .order_by(
            RestaurantOpeningHours.day_of_week,
            RestaurantOpeningHours.valid_from,
            RestaurantOpeningHours.opens_at,
            RestaurantOpeningHours.id,
        )
    )
    return list(result.scalars().all())
