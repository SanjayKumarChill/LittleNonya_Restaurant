from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.restaurant import RestaurantOpeningHoursResponse, RestaurantResponse
from app.services.restaurant import (
    get_public_restaurant,
    list_public_opening_hours,
    list_public_restaurants,
)

router = APIRouter(prefix="/restaurants", tags=["restaurants"])


def _database_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database temporarily unavailable",
    )


@router.get(
    "",
    response_model=list[RestaurantResponse],
    status_code=status.HTTP_200_OK,
    summary="List publicly visible restaurants",
)
async def get_restaurants(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db_session),
) -> list[RestaurantResponse]:
    try:
        return await list_public_restaurants(session, limit=limit, offset=offset)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc


@router.get(
    "/{restaurant_id}",
    response_model=RestaurantResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a publicly visible restaurant",
)
async def get_restaurant(
    restaurant_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> RestaurantResponse:
    try:
        restaurant = await get_public_restaurant(session, restaurant_id)
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return restaurant


@router.get(
    "/{restaurant_id}/opening-hours",
    response_model=list[RestaurantOpeningHoursResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve opening hours for a publicly visible restaurant",
)
async def get_restaurant_opening_hours(
    restaurant_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> list[RestaurantOpeningHoursResponse]:
    try:
        restaurant = await get_public_restaurant(session, restaurant_id)
        if restaurant is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
        opening_hours = await list_public_opening_hours(session, restaurant_id)
        return [
            {
                "id": hours.id,
                "restaurant_id": hours.restaurant_id,
                "timezone_name": restaurant.timezone_name,
                "day_of_week": hours.day_of_week,
                "opens_at": hours.opens_at,
                "closes_at": hours.closes_at,
                "closes_next_day": hours.closes_next_day,
                "is_closed": hours.is_closed,
                "valid_from": hours.valid_from,
                "valid_until": hours.valid_until,
            }
            for hours in opening_hours
        ]
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
