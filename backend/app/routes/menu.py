from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.menu import MenuCategoryResponse, MenuItemResponse
from app.services.menu import (
    get_public_category,
    get_public_item,
    list_public_categories,
    list_public_items,
)
from app.services.restaurant import get_public_restaurant

router = APIRouter(prefix="/restaurants/{restaurant_id}/menu", tags=["menu"])


def _database_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database temporarily unavailable",
    )


async def _require_public_restaurant(session: AsyncSession, restaurant_id: UUID) -> None:
    if await get_public_restaurant(session, restaurant_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")


@router.get(
    "/categories",
    response_model=list[MenuCategoryResponse],
    status_code=status.HTTP_200_OK,
    summary="List public menu categories",
)
async def get_menu_categories(
    restaurant_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> list[MenuCategoryResponse]:
    try:
        await _require_public_restaurant(session, restaurant_id)
        return await list_public_categories(session, restaurant_id, language=language)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc


@router.get(
    "/categories/{category_id}",
    response_model=MenuCategoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a public menu category",
)
async def get_menu_category(
    restaurant_id: UUID,
    category_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> MenuCategoryResponse:
    try:
        await _require_public_restaurant(session, restaurant_id)
        category = await get_public_category(
            session,
            restaurant_id,
            category_id,
            language=language,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu category not found")
    return category


@router.get(
    "/items",
    response_model=list[MenuItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List public menu items",
)
async def get_menu_items(
    restaurant_id: UUID,
    category_id: UUID | None = None,
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[MenuItemResponse]:
    try:
        await _require_public_restaurant(session, restaurant_id)
        return await list_public_items(
            session,
            restaurant_id,
            language=language,
            category_id=category_id,
            limit=limit,
            offset=offset,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc


@router.get(
    "/items/{item_id}",
    response_model=MenuItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a public menu item",
)
async def get_menu_item(
    restaurant_id: UUID,
    item_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> MenuItemResponse:
    try:
        await _require_public_restaurant(session, restaurant_id)
        item = await get_public_item(session, restaurant_id, item_id, language=language)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found")
    return item
