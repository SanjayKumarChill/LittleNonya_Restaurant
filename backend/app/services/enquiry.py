from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enquiry import Enquiry
from app.models.restaurant import Restaurant
from app.schemas.enquiry import EnquiryCreate


async def create_public_enquiry(
    session: AsyncSession,
    restaurant: Restaurant,
    payload: EnquiryCreate,
) -> Enquiry:
    enquiry = Enquiry(
        restaurant_id=restaurant.id,
        data_region_code=restaurant.country_code,
        customer_name=payload.customer_name,
        email=payload.email,
        phone=payload.phone,
        preferred_date=payload.preferred_date,
        preferred_time=payload.preferred_time,
        party_size=payload.party_size,
        customer_message=payload.customer_message,
        preferred_contact_method=payload.preferred_contact_method,
        language_code=payload.language_code,
        status="pending",
    )
    session.add(enquiry)
    await session.flush()
    await session.commit()
    return enquiry
