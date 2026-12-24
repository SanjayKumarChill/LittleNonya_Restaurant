from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

_UPLOAD_PATH_RE = re.compile(r"^/api/v1/uploads/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpg|png|webp|gif)$")
_LOCAL_IMAGE_RE = re.compile(r"^images/[a-zA-Z0-9._/-]+\.(jpg|jpeg|png|webp|gif)$")


def validate_media_url(value: str | None) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if len(raw) > 2048:
        raise ValueError("Image URL is too long")
    if _UPLOAD_PATH_RE.match(raw) or _LOCAL_IMAGE_RE.match(raw):
        return raw
    parsed = urlsplit(raw)
    if parsed.scheme == "https" and parsed.netloc:
        return raw
    if parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}:
        return raw
    raise ValueError("Image URL must be an https:// URL or an uploaded /api/v1/uploads/ image")


def validate_https_url(value: str | None) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if len(raw) > 2048:
        raise ValueError("URL is too long")
    parsed = urlsplit(raw)
    if parsed.scheme == "https" and parsed.netloc:
        return raw
    raise ValueError("URL must start with https://")


MediaUrl = Annotated[str | None, AfterValidator(validate_media_url)]
RequiredMediaUrl = Annotated[str, AfterValidator(validate_media_url)]
HttpsUrl = Annotated[str | None, AfterValidator(validate_https_url)]


class TranslationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language_code: str = Field(min_length=2, max_length=10)
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)


class TranslationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    language_code: str
    name: str
    description: str | None = None


class CategoryTranslationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language_code: str = Field(min_length=2, max_length=10)
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)


class CategoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category_code: str = Field(min_length=2, max_length=32, pattern=r"^[a-z][a-z0-9-]{1,30}$")
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True
    translations: list[CategoryTranslationInput] = Field(default_factory=list, max_length=10)


class CategoryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sort_order: int | None = Field(default=None, ge=0)
    is_active: bool | None = None
    translations: list[CategoryTranslationInput] | None = Field(default=None, max_length=10)


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category_code: str
    sort_order: int
    is_active: bool
    deleted_at: datetime | None = None
    translations: list[TranslationResponse] = Field(default_factory=list)


class ItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    category_id: UUID
    image_url: MediaUrl = None
    availability_status: str = Field(pattern=r"^(active|temporarily_unavailable|discontinued)$")
    sort_order: int = Field(default=0, ge=0)
    translations: list[TranslationInput] = Field(default_factory=list, max_length=10)


class ItemUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category_id: UUID | None = None
    image_url: MediaUrl = None
    availability_status: str | None = Field(default=None, pattern=r"^(active|temporarily_unavailable|discontinued)$")
    sort_order: int | None = Field(default=None, ge=0)
    translations: list[TranslationInput] | None = Field(default=None, max_length=10)


class ItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    item_code: str
    category_id: UUID
    image_url: str | None
    availability_status: str
    sort_order: int
    deleted_at: datetime | None = None
    translations: list[TranslationResponse] = Field(default_factory=list)


class PriceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    restaurant_id: UUID
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    effective_from: date
    effective_until: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_dates(self) -> "PriceInput":
        if self.effective_until is not None and self.effective_until < self.effective_from:
            raise ValueError("effective_until must not precede effective_from")
        return self


class AvailabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    restaurant_id: UUID
    is_available: bool
    reason_code: str | None = Field(default=None, max_length=40, pattern=r"^[a-z][a-z0-9_-]{1,38}$")
    effective_from: date
    effective_until: date | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "AvailabilityInput":
        if self.effective_until is not None and self.effective_until < self.effective_from:
            raise ValueError("effective_until must not precede effective_from")
        return self


class CollectionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collection_code: str = Field(min_length=2, max_length=48, pattern=r"^[a-z0-9][a-z0-9-]{1,46}$")
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)
    translations: list[CategoryTranslationInput] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_dates(self) -> "CollectionCreateRequest":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must not precede start_date")
        return self


class CollectionUpdateRequest(CollectionCreateRequest):
    collection_code: str | None = Field(default=None, min_length=2, max_length=48, pattern=r"^[a-z0-9][a-z0-9-]{1,46}$")
    start_date: date | None = None
    end_date: date | None = None
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0)
    translations: list[CategoryTranslationInput] | None = None


class CollectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    collection_code: str
    start_date: date | None
    end_date: date | None
    is_active: bool
    sort_order: int
    deleted_at: datetime | None = None
    translations: list[TranslationResponse] = Field(default_factory=list)


class SpecialItemCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collection_id: UUID
    item_code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    image_url: MediaUrl = None
    default_price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    default_currency_code: str | None = Field(default=None, pattern=r"^(CNY|SGD)$")
    availability_status: str = Field(pattern=r"^(available|unavailable|on_request|discontinued)$")
    sort_order: int = Field(default=0, ge=0)
    end_date: date | None = None
    translations: list[TranslationInput] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_default_pair(self) -> "SpecialItemCreateRequest":
        if (self.default_price is None) != (self.default_currency_code is None):
            raise ValueError("default_price and default_currency_code must be supplied together")
        return self


class SpecialItemUpdateRequest(SpecialItemCreateRequest):
    collection_id: UUID | None = None
    item_code: str | None = None
    default_price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    default_currency_code: str | None = Field(default=None, pattern=r"^(CNY|SGD)$")
    availability_status: str | None = Field(default=None, pattern=r"^(available|unavailable|on_request|discontinued)$")
    sort_order: int | None = Field(default=None, ge=0)
    end_date: date | None = None
    translations: list[TranslationInput] | None = None


class SpecialItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    collection_id: UUID
    item_code: str
    image_url: str | None
    default_price: Decimal | None
    default_currency_code: str | None
    availability_status: str
    sort_order: int
    end_date: date | None = None
    deleted_at: datetime | None = None
    translations: list[TranslationResponse] = Field(default_factory=list)


class PriceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    restaurant_id: UUID
    price: Decimal
    currency_code: str
    effective_from: date
    effective_until: date | None
    is_active: bool


class AvailabilityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    restaurant_id: UUID
    is_available: bool
    reason_code: str | None
    effective_from: date
    effective_until: date | None


class PriceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    effective_until: date | None = None
    is_active: bool | None = None


class AvailabilityUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_available: bool | None = None
    reason_code: str | None = Field(default=None, max_length=40, pattern=r"^[a-z][a-z0-9_-]{1,38}$")
    effective_until: date | None = None
