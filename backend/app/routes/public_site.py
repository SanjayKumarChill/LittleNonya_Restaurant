from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.database import get_db_session
from app.models.gallery import GalleryImage, GalleryImageTranslation
from app.models.menu import (
    MenuCategory,
    MenuCategoryTranslation,
    MenuItem,
    MenuItemTranslation,
    MenuPrice,
)
from app.models.special import (
    SpecialCollection,
    SpecialCollectionTranslation,
    SpecialItem,
    SpecialItemPrice,
    SpecialItemTranslation,
)

router = APIRouter(tags=["public website content"])


class PublicCategoryResponse(BaseModel):
    id: UUID
    category_code: str
    sort_order: int
    language_code: str | None
    name: str | None
    description: str | None


class PublicMenuItemResponse(BaseModel):
    id: UUID
    item_code: str
    category_id: UUID
    category_code: str
    category_language_code: str | None
    category_name: str | None
    language_code: str | None
    name: str | None
    description: str | None
    image_url: str | None
    availability_status: str
    is_available: bool
    price: Decimal | None = None
    currency_code: str | None = None


class PublicSpecialCollectionResponse(BaseModel):
    id: UUID
    collection_code: str
    start_date: date | None
    end_date: date | None
    sort_order: int
    language_code: str | None
    title: str | None
    description: str | None


class PublicSpecialItemResponse(BaseModel):
    id: UUID
    collection_id: UUID
    item_code: str
    language_code: str | None
    name: str | None
    description: str | None
    image_url: str | None
    availability_status: str
    is_available: bool
    price: Decimal | None = None
    currency_code: str | None = None
    end_date: date | None = None


class PublicGalleryItemResponse(BaseModel):
    id: UUID
    image_url: str
    category_code: str
    sort_order: int
    language_code: str | None
    alt_text: str | None
    caption: str | None


def _db_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database temporarily unavailable",
    )


@router.get("/menu/categories", response_model=list[PublicCategoryResponse])
async def list_site_menu_categories(
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    req_tr = aliased(MenuCategoryTranslation)
    fb_tr = aliased(MenuCategoryTranslation)
    stmt = (
        select(
            MenuCategory.id.label("id"),
            MenuCategory.category_code.label("category_code"),
            MenuCategory.sort_order.label("sort_order"),
            case(
                (req_tr.category_id.is_not(None), req_tr.language_code),
                (fb_tr.category_id.is_not(None), fb_tr.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(req_tr.name, fb_tr.name).label("name"),
            func.coalesce(req_tr.description, fb_tr.description).label("description"),
        )
        .select_from(MenuCategory)
        .outerjoin(req_tr, and_(req_tr.category_id == MenuCategory.id, req_tr.language_code == language))
        .outerjoin(fb_tr, and_(fb_tr.category_id == MenuCategory.id, fb_tr.language_code == "en"))
        .where(MenuCategory.is_active.is_(True), MenuCategory.deleted_at.is_(None))
        .order_by(MenuCategory.sort_order, MenuCategory.category_code, MenuCategory.id)
    )
    try:
        return [dict(row) for row in (await session.execute(stmt)).mappings().all()]
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc) from exc


@router.get("/menu/items", response_model=list[PublicMenuItemResponse])
async def list_site_menu_items(
    language: str = Query(default="en", min_length=2, max_length=10),
    category_id: UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    req_item = aliased(MenuItemTranslation)
    fb_item = aliased(MenuItemTranslation)
    req_cat = aliased(MenuCategoryTranslation)
    fb_cat = aliased(MenuCategoryTranslation)
    price_rank = func.row_number().over(
        partition_by=MenuPrice.menu_item_id,
        order_by=(MenuPrice.effective_from.desc(), MenuPrice.id.desc()),
    ).label("price_rank")
    prices = (
        select(
            MenuPrice.menu_item_id.label("menu_item_id"),
            MenuPrice.price.label("price"),
            MenuPrice.currency_code.label("currency_code"),
            price_rank,
        )
        .where(
            MenuPrice.is_active.is_(True),
            MenuPrice.effective_from <= func.current_date(),
            or_(MenuPrice.effective_until.is_(None), MenuPrice.effective_until >= func.current_date()),
        )
        .subquery("site_current_menu_prices")
    )
    stmt = (
        select(
            MenuItem.id.label("id"),
            MenuItem.item_code.label("item_code"),
            MenuItem.category_id.label("category_id"),
            MenuCategory.category_code.label("category_code"),
            case(
                (req_cat.category_id.is_not(None), req_cat.language_code),
                (fb_cat.category_id.is_not(None), fb_cat.language_code),
                else_=None,
            ).label("category_language_code"),
            func.coalesce(req_cat.name, fb_cat.name).label("category_name"),
            case(
                (req_item.item_id.is_not(None), req_item.language_code),
                (fb_item.item_id.is_not(None), fb_item.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(req_item.name, fb_item.name).label("name"),
            func.coalesce(req_item.description, fb_item.description).label("description"),
            MenuItem.image_url.label("image_url"),
            MenuItem.availability_status.label("availability_status"),
            (MenuItem.availability_status == "active").label("is_available"),
            prices.c.price.label("price"),
            prices.c.currency_code.label("currency_code"),
        )
        .select_from(MenuItem)
        .join(MenuCategory, MenuCategory.id == MenuItem.category_id)
        .outerjoin(prices, and_(prices.c.menu_item_id == MenuItem.id, prices.c.price_rank == 1))
        .outerjoin(req_cat, and_(req_cat.category_id == MenuCategory.id, req_cat.language_code == language))
        .outerjoin(fb_cat, and_(fb_cat.category_id == MenuCategory.id, fb_cat.language_code == "en"))
        .outerjoin(req_item, and_(req_item.item_id == MenuItem.id, req_item.language_code == language))
        .outerjoin(fb_item, and_(fb_item.item_id == MenuItem.id, fb_item.language_code == "en"))
        .where(
            MenuCategory.is_active.is_(True),
            MenuCategory.deleted_at.is_(None),
            MenuItem.deleted_at.is_(None),
            MenuItem.availability_status != "discontinued",
        )
        .order_by(MenuCategory.sort_order, MenuItem.sort_order, MenuItem.item_code, MenuItem.id)
        .limit(limit)
        .offset(offset)
    )
    if category_id is not None:
        stmt = stmt.where(MenuItem.category_id == category_id)
    try:
        return [dict(row) for row in (await session.execute(stmt)).mappings().all()]
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc) from exc


@router.get("/special-collections", response_model=list[PublicSpecialCollectionResponse])
async def list_site_special_collections(
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    req_tr = aliased(SpecialCollectionTranslation)
    fb_tr = aliased(SpecialCollectionTranslation)
    stmt = (
        select(
            SpecialCollection.id.label("id"),
            SpecialCollection.collection_code.label("collection_code"),
            SpecialCollection.start_date.label("start_date"),
            SpecialCollection.end_date.label("end_date"),
            SpecialCollection.sort_order.label("sort_order"),
            case(
                (req_tr.collection_id.is_not(None), req_tr.language_code),
                (fb_tr.collection_id.is_not(None), fb_tr.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(req_tr.title, fb_tr.title).label("title"),
            func.coalesce(req_tr.description, fb_tr.description).label("description"),
        )
        .select_from(SpecialCollection)
        .outerjoin(req_tr, and_(req_tr.collection_id == SpecialCollection.id, req_tr.language_code == language))
        .outerjoin(fb_tr, and_(fb_tr.collection_id == SpecialCollection.id, fb_tr.language_code == "en"))
        .where(
            SpecialCollection.is_active.is_(True),
            SpecialCollection.deleted_at.is_(None),
            or_(SpecialCollection.start_date.is_(None), SpecialCollection.start_date <= func.current_date()),
            or_(SpecialCollection.end_date.is_(None), SpecialCollection.end_date >= func.current_date()),
        )
        .order_by(SpecialCollection.sort_order, SpecialCollection.start_date, SpecialCollection.collection_code)
        .limit(limit)
        .offset(offset)
    )
    try:
        return [dict(row) for row in (await session.execute(stmt)).mappings().all()]
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc) from exc


@router.get("/special-collections/{collection_id}/items", response_model=list[PublicSpecialItemResponse])
async def list_site_special_items(
    collection_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    req_tr = aliased(SpecialItemTranslation)
    fb_tr = aliased(SpecialItemTranslation)
    price_rank = func.row_number().over(
        partition_by=SpecialItemPrice.special_item_id,
        order_by=(SpecialItemPrice.effective_from.desc(), SpecialItemPrice.id.desc()),
    ).label("price_rank")
    prices = (
        select(
            SpecialItemPrice.special_item_id.label("special_item_id"),
            SpecialItemPrice.price.label("price"),
            SpecialItemPrice.currency_code.label("currency_code"),
            price_rank,
        )
        .where(
            SpecialItemPrice.is_active.is_(True),
            SpecialItemPrice.effective_from <= func.current_date(),
            or_(SpecialItemPrice.effective_until.is_(None), SpecialItemPrice.effective_until >= func.current_date()),
        )
        .subquery("site_current_special_prices")
    )
    stmt = (
        select(
            SpecialItem.id.label("id"),
            SpecialItem.collection_id.label("collection_id"),
            SpecialItem.item_code.label("item_code"),
            case(
                (req_tr.special_item_id.is_not(None), req_tr.language_code),
                (fb_tr.special_item_id.is_not(None), fb_tr.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(req_tr.name, fb_tr.name).label("name"),
            func.coalesce(req_tr.description, fb_tr.description).label("description"),
            SpecialItem.image_url.label("image_url"),
            SpecialItem.availability_status.label("availability_status"),
            (SpecialItem.availability_status == "available").label("is_available"),
            func.coalesce(prices.c.price, SpecialItem.default_price).label("price"),
            func.coalesce(prices.c.currency_code, SpecialItem.default_currency_code).label("currency_code"),
            SpecialItem.end_date.label("end_date"),
        )
        .select_from(SpecialItem)
        .join(SpecialCollection, SpecialCollection.id == SpecialItem.collection_id)
        .outerjoin(prices, and_(prices.c.special_item_id == SpecialItem.id, prices.c.price_rank == 1))
        .outerjoin(req_tr, and_(req_tr.special_item_id == SpecialItem.id, req_tr.language_code == language))
        .outerjoin(fb_tr, and_(fb_tr.special_item_id == SpecialItem.id, fb_tr.language_code == "en"))
        .where(
            SpecialCollection.id == collection_id,
            SpecialCollection.is_active.is_(True),
            SpecialCollection.deleted_at.is_(None),
            SpecialItem.deleted_at.is_(None),
            SpecialItem.availability_status != "discontinued",
            or_(SpecialItem.end_date.is_(None), SpecialItem.end_date >= func.current_date()),
        )
        .order_by(SpecialItem.sort_order, SpecialItem.created_at.desc(), SpecialItem.item_code, SpecialItem.id)
        .limit(limit)
        .offset(offset)
    )
    try:
        return [dict(row) for row in (await session.execute(stmt)).mappings().all()]
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc) from exc


@router.get("/gallery", response_model=list[PublicGalleryItemResponse])
async def list_site_gallery(
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    req_tr = aliased(GalleryImageTranslation)
    fb_tr = aliased(GalleryImageTranslation)
    stmt = (
        select(
            GalleryImage.id.label("id"),
            GalleryImage.image_url.label("image_url"),
            GalleryImage.category_code.label("category_code"),
            GalleryImage.sort_order.label("sort_order"),
            case(
                (req_tr.gallery_image_id.is_not(None), req_tr.language_code),
                (fb_tr.gallery_image_id.is_not(None), fb_tr.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(req_tr.alt_text, fb_tr.alt_text, GalleryImage.alt_text).label("alt_text"),
            func.coalesce(req_tr.caption, fb_tr.caption).label("caption"),
        )
        .select_from(GalleryImage)
        .outerjoin(req_tr, and_(req_tr.gallery_image_id == GalleryImage.id, req_tr.language_code == language))
        .outerjoin(fb_tr, and_(fb_tr.gallery_image_id == GalleryImage.id, fb_tr.language_code == "en"))
        .where(GalleryImage.is_published.is_(True), GalleryImage.deleted_at.is_(None))
        .order_by(GalleryImage.sort_order, GalleryImage.created_at.desc(), GalleryImage.id)
        .limit(limit)
        .offset(offset)
    )
    try:
        return [dict(row) for row in (await session.execute(stmt)).mappings().all()]
    except SQLAlchemyError as exc:
        raise _db_unavailable(exc) from exc
