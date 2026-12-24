from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enquiry import Feedback
from app.models.restaurant import Restaurant
from app.schemas.feedback import FeedbackCreate


async def create_public_feedback(
    session: AsyncSession,
    restaurant: Restaurant,
    payload: FeedbackCreate,
) -> Feedback:
    feedback = Feedback(
        restaurant_id=restaurant.id,
        data_region_code=restaurant.country_code,
        customer_name=payload.customer_name,
        rating=payload.rating,
        feedback_message=payload.feedback_message,
        visit_date=payload.visit_date,
        language_code=payload.language_code,
        publication_status="hidden",
    )
    session.add(feedback)
    await session.flush()
    await session.commit()
    return feedback
