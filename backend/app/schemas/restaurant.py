from datetime import date, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    branch_name: str
    branch_code: str
    country_code: str
    city: str | None
    address: str | None
    phone: str | None
    whatsapp: str | None
    email: str | None
    currency_code: str
    timezone_name: str
    google_maps_url: str | None


class RestaurantOpeningHoursResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    timezone_name: str
    day_of_week: int
    opens_at: time | None
    closes_at: time | None
    closes_next_day: bool
    is_closed: bool
    valid_from: date
    valid_until: date | None
