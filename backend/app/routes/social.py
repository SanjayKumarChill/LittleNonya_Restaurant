from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.social import SocialLinkResponse
from app.services.restaurant import get_public_restaurant
from app.services.social import list_public_social_links

router = APIRouter(prefix="/restaurants/{restaurant_id}/social-links", tags=["social links"])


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
    response_model=list[SocialLinkResponse],
    status_code=status.HTTP_200_OK,
    summary="List public social links",
)
async def get_social_links(
    restaurant_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> list[SocialLinkResponse]:
    try:
        await _require_public_restaurant(session, restaurant_id)
        return await list_public_social_links(session, restaurant_id)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
