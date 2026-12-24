from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.enquiry import EnquiryCreate, EnquirySubmissionResponse
from app.services.admin_rate_limit import RateLimitExceeded, enforce_public_form_rate_limit
from app.services.enquiry import create_public_enquiry
from app.services.restaurant import get_public_restaurant

router = APIRouter(prefix="/restaurants/{restaurant_id}/enquiries", tags=["enquiries"])


def _database_unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database temporarily unavailable",
    )


@router.post(
    "",
    response_model=EnquirySubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a customer enquiry",
)
async def submit_enquiry(
    restaurant_id: UUID,
    request: Request,
    payload: EnquiryCreate,
    session: AsyncSession = Depends(get_db_session),
) -> EnquirySubmissionResponse:
    try:
        await enforce_public_form_rate_limit(session, request, form_name="enquiry")
        restaurant = await get_public_restaurant(session, restaurant_id)
        if restaurant is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
        enquiry = await create_public_enquiry(session, restaurant, payload)
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many enquiries submitted. Please try again later.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _database_unavailable(exc) from exc
    return EnquirySubmissionResponse(id=enquiry.id, status="pending")
