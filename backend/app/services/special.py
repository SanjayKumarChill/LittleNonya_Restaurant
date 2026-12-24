from uuid import UUID

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.restaurant import Restaurant
from app.models.special import (
    SpecialCollection,
    SpecialCollectionTranslation,
    SpecialItem,
    SpecialItemAvailability,
    SpecialItemPrice,
    SpecialItemTranslation,
)


def _public_restaurant_exists(restaurant_id: UUID):
    return exists(
        select(Restaurant.id).where(
            Restaurant.id == restaurant_id,
            Restaurant.is_active.is_(True),
            Restaurant.deleted_at.is_(None),
        )
    )


def _public_collection_filters(restaurant_id: UUID):
    return (
        _public_restaurant_exists(restaurant_id),
        SpecialCollection.is_active.is_(True),
        SpecialCollection.deleted_at.is_(None),
        or_(SpecialCollection.start_date.is_(None), SpecialCollection.start_date <= func.current_date()),
        or_(SpecialCollection.end_date.is_(None), SpecialCollection.end_date >= func.current_date()),
    )


def _collection_query(restaurant_id: UUID, *, language: str, collection_id: UUID | None = None):
    requested = aliased(SpecialCollectionTranslation)
    fallback = aliased(SpecialCollectionTranslation)
    stmt = (
        select(
            SpecialCollection.id.label("id"),
            SpecialCollection.collection_code.label("collection_code"),
            SpecialCollection.start_date.label("start_date"),
            SpecialCollection.end_date.label("end_date"),
            SpecialCollection.sort_order.label("sort_order"),
            case(
                (requested.collection_id.is_not(None), requested.language_code),
                (fallback.collection_id.is_not(None), fallback.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(requested.title, fallback.title).label("title"),
            func.coalesce(requested.description, fallback.description).label("description"),
        )
        .select_from(SpecialCollection)
        .outerjoin(
            requested,
            and_(
                requested.collection_id == SpecialCollection.id,
                requested.language_code == language,
            ),
        )
        .outerjoin(
            fallback,
            and_(
                fallback.collection_id == SpecialCollection.id,
                fallback.language_code == "en",
            ),
        )
        .where(*_public_collection_filters(restaurant_id))
        .order_by(SpecialCollection.sort_order, SpecialCollection.start_date, SpecialCollection.collection_code)
    )
    if collection_id is not None:
        stmt = stmt.where(SpecialCollection.id == collection_id)
    return stmt


async def list_public_collections(
    session: AsyncSession,
    restaurant_id: UUID,
    *,
    language: str,
    limit: int,
    offset: int,
) -> list[dict]:
    result = await session.execute(
        _collection_query(restaurant_id, language=language).limit(limit).offset(offset)
    )
    return [dict(row) for row in result.mappings().all()]


async def get_public_collection(
    session: AsyncSession,
    restaurant_id: UUID,
    collection_id: UUID,
    *,
    language: str,
) -> dict | None:
    result = await session.execute(
        _collection_query(restaurant_id, language=language, collection_id=collection_id)
    )
    row = result.mappings().first()
    return dict(row) if row else None


def _current_price_query(restaurant_id: UUID):
    rank = func.row_number().over(
        partition_by=SpecialItemPrice.special_item_id,
        order_by=(SpecialItemPrice.effective_from.desc(), SpecialItemPrice.id.desc()),
    ).label("price_rank")
    return (
        select(
            SpecialItemPrice.special_item_id.label("special_item_id"),
            SpecialItemPrice.price.label("price"),
            SpecialItemPrice.currency_code.label("currency_code"),
            SpecialItemPrice.effective_from.label("price_effective_from"),
            SpecialItemPrice.effective_until.label("price_effective_until"),
            rank,
        )
        .where(
            SpecialItemPrice.restaurant_id == restaurant_id,
            SpecialItemPrice.is_active.is_(True),
            SpecialItemPrice.effective_from <= func.current_date(),
            or_(SpecialItemPrice.effective_until.is_(None), SpecialItemPrice.effective_until >= func.current_date()),
        )
        .subquery("current_special_item_prices")
    )


def _current_availability_query(restaurant_id: UUID):
    rank = func.row_number().over(
        partition_by=SpecialItemAvailability.special_item_id,
        order_by=(SpecialItemAvailability.effective_from.desc(), SpecialItemAvailability.id.desc()),
    ).label("availability_rank")
    return (
        select(
            SpecialItemAvailability.special_item_id.label("special_item_id"),
            SpecialItemAvailability.is_available.label("is_available"),
            SpecialItemAvailability.reason_code.label("availability_reason"),
            rank,
        )
        .where(
            SpecialItemAvailability.restaurant_id == restaurant_id,
            SpecialItemAvailability.effective_from <= func.current_date(),
            or_(
                SpecialItemAvailability.effective_until.is_(None),
                SpecialItemAvailability.effective_until >= func.current_date(),
            ),
        )
        .subquery("current_special_item_availability")
    )


def _special_items_query(
    restaurant_id: UUID,
    collection_id: UUID,
    *,
    language: str,
    item_id: UUID | None = None,
):
    requested = aliased(SpecialItemTranslation)
    fallback = aliased(SpecialItemTranslation)
    prices = _current_price_query(restaurant_id)
    availability = _current_availability_query(restaurant_id)
    is_available = case(
        (
            availability.c.special_item_id.is_(None),
            SpecialItem.availability_status == "available",
        ),
        else_=availability.c.is_available,
    ).label("is_available")

    stmt = (
        select(
            SpecialItem.id.label("id"),
            SpecialItem.collection_id.label("collection_id"),
            SpecialItem.item_code.label("item_code"),
            case(
                (requested.special_item_id.is_not(None), requested.language_code),
                (fallback.special_item_id.is_not(None), fallback.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(requested.name, fallback.name).label("name"),
            func.coalesce(requested.description, fallback.description).label("description"),
            SpecialItem.image_url.label("image_url"),
            SpecialItem.availability_status.label("availability_status"),
            is_available,
            availability.c.availability_reason.label("availability_reason"),
            prices.c.price.label("price"),
            prices.c.currency_code.label("currency_code"),
            prices.c.price_effective_from.label("price_effective_from"),
            prices.c.price_effective_until.label("price_effective_until"),
        )
        .select_from(SpecialItem)
        .join(SpecialCollection, SpecialCollection.id == SpecialItem.collection_id)
        .join(Restaurant, Restaurant.id == restaurant_id)
        .join(
            prices,
            and_(
                prices.c.special_item_id == SpecialItem.id,
                prices.c.price_rank == 1,
                prices.c.currency_code == Restaurant.currency_code,
            ),
        )
        .outerjoin(
            availability,
            and_(
                availability.c.special_item_id == SpecialItem.id,
                availability.c.availability_rank == 1,
            ),
        )
        .outerjoin(
            requested,
            and_(requested.special_item_id == SpecialItem.id, requested.language_code == language),
        )
        .outerjoin(
            fallback,
            and_(fallback.special_item_id == SpecialItem.id, fallback.language_code == "en"),
        )
        .where(
            *_public_collection_filters(restaurant_id),
            SpecialCollection.id == collection_id,
            SpecialItem.deleted_at.is_(None),
            SpecialItem.availability_status != "discontinued",
        )
        .order_by(SpecialItem.sort_order, SpecialItem.item_code, SpecialItem.id)
    )
    if item_id is not None:
        stmt = stmt.where(SpecialItem.id == item_id)
    return stmt


async def list_public_items(
    session: AsyncSession,
    restaurant_id: UUID,
    collection_id: UUID,
    *,
    language: str,
    limit: int,
    offset: int,
) -> list[dict]:
    result = await session.execute(
        _special_items_query(restaurant_id, collection_id, language=language)
        .limit(limit)
        .offset(offset)
    )
    return [dict(row) for row in result.mappings().all()]


async def get_public_item(
    session: AsyncSession,
    restaurant_id: UUID,
    collection_id: UUID,
    item_id: UUID,
    *,
    language: str,
) -> dict | None:
    result = await session.execute(
        _special_items_query(
            restaurant_id,
            collection_id,
            language=language,
            item_id=item_id,
        )
    )
    row = result.mappings().first()
    return dict(row) if row else None
