from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.database import check_database_connection

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": "little-nonya-api",
        "version": settings.app_version,
    }


@router.get("/health/db")
async def database_health_check() -> JSONResponse:
    is_connected = await check_database_connection()
    if is_connected:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "healthy", "database": "connected"},
        )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "unhealthy", "database": "disconnected"},
    )
