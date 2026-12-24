from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class SpecialCollectionResponse(BaseModel):
    id: UUID
    collection_code: str
    start_date: date | None
    end_date: date | None
    sort_order: int
    language_code: str | None
    title: str | None
    description: str | None


class SpecialItemResponse(BaseModel):
    id: UUID
    collection_id: UUID
    item_code: str
    language_code: str | None
    name: str | None
    description: str | None
    image_url: str | None
    availability_status: str
    is_available: bool
    availability_reason: str | None
    price: Decimal
    currency_code: str
    price_effective_from: date
    price_effective_until: date | None
