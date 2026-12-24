from uuid import UUID

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.orm import aliased
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.menu import (
    MenuCategory,
    MenuCategoryTranslation,
    MenuItem,
    MenuItemAvailability,
    MenuItemTranslation,
    MenuPrice,
)
from app.models.restaurant import Restaurant


def _public_restaurant_exists(restaurant_id: UUID):
    return exists(
        select(Restaurant.id).where(
            Restaurant.id == restaurant_id,
            Restaurant.is_active.is_(True),
            Restaurant.deleted_at.is_(None),
        )
    )


def _category_translation_joins(language: str):
    requested = aliased(MenuCategoryTranslation)
    fallback = aliased(MenuCategoryTranslation)
    return (
        requested,
        fallback,
        [
            (
                requested,
                and_(
                    requested.category_id == MenuCategory.id,
                    requested.language_code == language,
                ),
            ),
            (
                fallback,
                and_(
                    fallback.category_id == MenuCategory.id,
                    fallback.language_code == "en",
                ),
            ),
        ],
    )


async def list_public_categories(
    session: AsyncSession,
    restaurant_id: UUID,
    *,
    language: str,
) -> list[dict]:
    requested, fallback, joins = _category_translation_joins(language)
    stmt = (
        select(
            MenuCategory.id.label("id"),
            MenuCategory.category_code.label("category_code"),
            MenuCategory.sort_order.label("sort_order"),
            case(
                (requested.category_id.is_not(None), requested.language_code),
                (fallback.category_id.is_not(None), fallback.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(requested.name, fallback.name).label("name"),
            func.coalesce(requested.description, fallback.description).label("description"),
        )
        .select_from(MenuCategory)
        .outerjoin(joins[0][0], joins[0][1])
        .outerjoin(joins[1][0], joins[1][1])
        .where(
            _public_restaurant_exists(restaurant_id),
            MenuCategory.is_active.is_(True),
            MenuCategory.deleted_at.is_(None),
        )
        .order_by(MenuCategory.sort_order, MenuCategory.category_code, MenuCategory.id)
    )
    result = await session.execute(stmt)
    return [dict(row) for row in result.mappings().all()]


async def get_public_category(
    session: AsyncSession,
    restaurant_id: UUID,
    category_id: UUID,
    *,
    language: str,
) -> dict | None:
    requested, fallback, joins = _category_translation_joins(language)
    stmt = (
        select(
            MenuCategory.id.label("id"),
            MenuCategory.category_code.label("category_code"),
            MenuCategory.sort_order.label("sort_order"),
            case(
                (requested.category_id.is_not(None), requested.language_code),
                (fallback.category_id.is_not(None), fallback.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(requested.name, fallback.name).label("name"),
            func.coalesce(requested.description, fallback.description).label("description"),
        )
        .select_from(MenuCategory)
        .outerjoin(joins[0][0], joins[0][1])
        .outerjoin(joins[1][0], joins[1][1])
        .where(
            _public_restaurant_exists(restaurant_id),
            MenuCategory.id == category_id,
            MenuCategory.is_active.is_(True),
            MenuCategory.deleted_at.is_(None),
        )
    )
    result = await session.execute(stmt)
    row = result.mappings().first()
    return dict(row) if row else None


def _current_price_query(restaurant_id: UUID):
    rank = func.row_number().over(
        partition_by=MenuPrice.menu_item_id,
        order_by=(MenuPrice.effective_from.desc(), MenuPrice.id.desc()),
    ).label("price_rank")
    return (
        select(
            MenuPrice.menu_item_id.label("menu_item_id"),
            MenuPrice.price.label("price"),
            MenuPrice.currency_code.label("currency_code"),
            MenuPrice.effective_from.label("price_effective_from"),
            MenuPrice.effective_until.label("price_effective_until"),
            rank,
        )
        .where(
            MenuPrice.restaurant_id == restaurant_id,
            MenuPrice.is_active.is_(True),
            MenuPrice.effective_from <= func.current_date(),
            or_(MenuPrice.effective_until.is_(None), MenuPrice.effective_until >= func.current_date()),
        )
        .subquery("current_menu_prices")
    )


def _current_availability_query(restaurant_id: UUID):
    rank = func.row_number().over(
        partition_by=MenuItemAvailability.menu_item_id,
        order_by=(MenuItemAvailability.effective_from.desc(), MenuItemAvailability.id.desc()),
    ).label("availability_rank")
    return (
        select(
            MenuItemAvailability.menu_item_id.label("menu_item_id"),
            MenuItemAvailability.is_available.label("is_available"),
            MenuItemAvailability.reason_code.label("availability_reason"),
            rank,
        )
        .where(
            MenuItemAvailability.restaurant_id == restaurant_id,
            MenuItemAvailability.effective_from <= func.current_date(),
            or_(
                MenuItemAvailability.effective_until.is_(None),
                MenuItemAvailability.effective_until >= func.current_date(),
            ),
        )
        .subquery("current_menu_availability")
    )


def _menu_items_query(
    restaurant_id: UUID,
    *,
    language: str,
    category_id: UUID | None = None,
    item_id: UUID | None = None,
):
    requested_item = aliased(MenuItemTranslation)
    fallback_item = aliased(MenuItemTranslation)
    requested_category = aliased(MenuCategoryTranslation)
    fallback_category = aliased(MenuCategoryTranslation)
    prices = _current_price_query(restaurant_id)
    availability = _current_availability_query(restaurant_id)

    is_available = case(
        (availability.c.menu_item_id.is_(None), MenuItem.availability_status == "active"),
        else_=availability.c.is_available,
    ).label("is_available")

    stmt = (
        select(
            MenuItem.id.label("id"),
            MenuItem.item_code.label("item_code"),
            MenuItem.category_id.label("category_id"),
            MenuCategory.category_code.label("category_code"),
            case(
                (requested_category.category_id.is_not(None), requested_category.language_code),
                (fallback_category.category_id.is_not(None), fallback_category.language_code),
                else_=None,
            ).label("category_language_code"),
            func.coalesce(requested_category.name, fallback_category.name).label("category_name"),
            case(
                (requested_item.item_id.is_not(None), requested_item.language_code),
                (fallback_item.item_id.is_not(None), fallback_item.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(requested_item.name, fallback_item.name).label("name"),
            func.coalesce(requested_item.description, fallback_item.description).label("description"),
            MenuItem.image_url.label("image_url"),
            MenuItem.availability_status.label("availability_status"),
            is_available,
            availability.c.availability_reason.label("availability_reason"),
            prices.c.price.label("price"),
            prices.c.currency_code.label("currency_code"),
            prices.c.price_effective_from.label("price_effective_from"),
            prices.c.price_effective_until.label("price_effective_until"),
        )
        .select_from(MenuItem)
        .join(MenuCategory, MenuCategory.id == MenuItem.category_id)
        .join(Restaurant, Restaurant.id == restaurant_id)
        .join(
            prices,
            and_(
                prices.c.menu_item_id == MenuItem.id,
                prices.c.price_rank == 1,
                prices.c.currency_code == Restaurant.currency_code,
            ),
        )
        .outerjoin(
            availability,
            and_(
                availability.c.menu_item_id == MenuItem.id,
                availability.c.availability_rank == 1,
            ),
        )
        .outerjoin(
            requested_category,
            and_(
                requested_category.category_id == MenuCategory.id,
                requested_category.language_code == language,
            ),
        )
        .outerjoin(
            fallback_category,
            and_(
                fallback_category.category_id == MenuCategory.id,
                fallback_category.language_code == "en",
            ),
        )
        .outerjoin(
            requested_item,
            and_(requested_item.item_id == MenuItem.id, requested_item.language_code == language),
        )
        .outerjoin(
            fallback_item,
            and_(fallback_item.item_id == MenuItem.id, fallback_item.language_code == "en"),
        )
        .where(
            Restaurant.is_active.is_(True),
            Restaurant.deleted_at.is_(None),
            MenuCategory.is_active.is_(True),
            MenuCategory.deleted_at.is_(None),
            MenuItem.availability_status == "active",
            MenuItem.deleted_at.is_(None),
        )
        .order_by(MenuCategory.sort_order, MenuItem.sort_order, MenuItem.item_code, MenuItem.id)
    )
    if category_id is not None:
        stmt = stmt.where(MenuItem.category_id == category_id)
    if item_id is not None:
        stmt = stmt.where(MenuItem.id == item_id)
    return stmt


async def list_public_items(
    session: AsyncSession,
    restaurant_id: UUID,
    *,
    language: str,
    category_id: UUID | None = None,
    limit: int,
    offset: int,
) -> list[dict]:
    result = await session.execute(
        _menu_items_query(
            restaurant_id,
            language=language,
            category_id=category_id,
        )
        .limit(limit)
        .offset(offset)
    )
    return [dict(row) for row in result.mappings().all()]


async def get_public_item(
    session: AsyncSession,
    restaurant_id: UUID,
    item_id: UUID,
    *,
    language: str,
) -> dict | None:
    result = await session.execute(
        _menu_items_query(restaurant_id, language=language, item_id=item_id)
    )
    row = result.mappings().first()
    return dict(row) if row else None
