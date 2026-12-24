from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.special import SpecialCollectionResponse, SpecialItemResponse
from app.services.restaurant import get_public_restaurant
from app.services.special import (
    get_public_collection,
    get_public_item,
    list_public_collections,
    list_public_items,
)

router = APIRouter(
    prefix="/restaurants/{restaurant_id}/special-collections",
    tags=["special collections"],
)


def _database_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database temporarily unavailable",
    )


async def _require_public_restaurant(session: AsyncSession, restaurant_id: UUID) -> None:
    if await get_public_restaurant(session, restaurant_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")


@router.get(
    "",
    response_model=list[SpecialCollectionResponse],
    status_code=status.HTTP_200_OK,
    summary="List current public special collections",
)
async def get_special_collections(
    restaurant_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[SpecialCollectionResponse]:
    try:
        await _require_public_restaurant(session, restaurant_id)
        return await list_public_collections(
            session,
            restaurant_id,
            language=language,
            limit=limit,
            offset=offset,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc


@router.get(
    "/{collection_id}",
    response_model=SpecialCollectionResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a current public special collection",
)
async def get_special_collection(
    restaurant_id: UUID,
    collection_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> SpecialCollectionResponse:
    try:
        await _require_public_restaurant(session, restaurant_id)
        collection = await get_public_collection(
            session,
            restaurant_id,
            collection_id,
            language=language,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if collection is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Special collection not found")
    return collection


@router.get(
    "/{collection_id}/items",
    response_model=list[SpecialItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List current public items in a special collection",
)
async def get_special_items(
    restaurant_id: UUID,
    collection_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[SpecialItemResponse]:
    try:
        await _require_public_restaurant(session, restaurant_id)
        return await list_public_items(
            session,
            restaurant_id,
            collection_id,
            language=language,
            limit=limit,
            offset=offset,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc


@router.get(
    "/{collection_id}/items/{item_id}",
    response_model=SpecialItemResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a current public special item",
)
async def get_special_item(
    restaurant_id: UUID,
    collection_id: UUID,
    item_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> SpecialItemResponse:
    try:
        await _require_public_restaurant(session, restaurant_id)
        item = await get_public_item(
            session,
            restaurant_id,
            collection_id,
            item_id,
            language=language,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Special item not found")
    return item
