from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.gallery import GalleryImageResponse
from app.services.gallery import get_public_gallery_image, list_public_gallery_images
from app.services.restaurant import get_public_restaurant

router = APIRouter(prefix="/restaurants/{restaurant_id}/gallery", tags=["gallery"])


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
    response_model=list[GalleryImageResponse],
    status_code=status.HTTP_200_OK,
    summary="List public gallery images",
)
async def get_gallery_images(
    restaurant_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[GalleryImageResponse]:
    try:
        await _require_public_restaurant(session, restaurant_id)
        return await list_public_gallery_images(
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
    "/{image_id}",
    response_model=GalleryImageResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a public gallery image",
)
async def get_gallery_image(
    restaurant_id: UUID,
    image_id: UUID,
    language: str = Query(default="en", min_length=2, max_length=10),
    session: AsyncSession = Depends(get_db_session),
) -> GalleryImageResponse:
    try:
        await _require_public_restaurant(session, restaurant_id)
        image = await get_public_gallery_image(
            session,
            restaurant_id,
            image_id,
            language=language,
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gallery image not found")
    return image
