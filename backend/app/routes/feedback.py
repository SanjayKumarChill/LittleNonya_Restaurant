from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.feedback import FeedbackCreate, FeedbackSubmissionResponse
from app.services.admin_rate_limit import RateLimitExceeded, enforce_public_form_rate_limit
from app.services.feedback import create_public_feedback
from app.services.restaurant import get_public_restaurant

router = APIRouter(prefix="/restaurants/{restaurant_id}/feedback", tags=["feedback"])


def _database_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database temporarily unavailable",
    )


@router.post(
    "",
    response_model=FeedbackSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit restaurant feedback",
)
async def submit_feedback(
    restaurant_id: UUID,
    request: Request,
    payload: FeedbackCreate,
    session: AsyncSession = Depends(get_db_session),
) -> FeedbackSubmissionResponse:
    try:
        await enforce_public_form_rate_limit(session, request, form_name="feedback")
        restaurant = await get_public_restaurant(session, restaurant_id)
        if restaurant is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
        feedback = await create_public_feedback(session, restaurant, payload)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many feedback submissions. Please try again later.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    return FeedbackSubmissionResponse(id=feedback.id)
