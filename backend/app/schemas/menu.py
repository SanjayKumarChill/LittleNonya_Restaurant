from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class MenuCategoryResponse(BaseModel):
    id: UUID
    category_code: str
    sort_order: int
    language_code: str | None
    name: str | None
    description: str | None


class MenuItemResponse(BaseModel):
    id: UUID
    item_code: str
    category_id: UUID
    category_code: str
    category_language_code: str | None
    category_name: str | None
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
