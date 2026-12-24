from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.reference import CurrencyResponse, LanguageResponse
from app.services.reference import list_active_currencies, list_active_languages

router = APIRouter(tags=["reference data"])


@router.get(
    "/languages",
    response_model=list[LanguageResponse],
    status_code=status.HTTP_200_OK,
    summary="List active languages",
)
async def get_languages(
    session: AsyncSession = Depends(get_db_session),
) -> list[LanguageResponse]:
    try:
        return await list_active_languages(session)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Reference data temporarily unavailable",
        ) from exc


@router.get(
    "/currencies",
    response_model=list[CurrencyResponse],
    status_code=status.HTTP_200_OK,
    summary="List active currencies",
)
async def get_currencies(
    session: AsyncSession = Depends(get_db_session),
) -> list[CurrencyResponse]:
    try:
        return await list_active_currencies(session)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Reference data temporarily unavailable",
        ) from exc
