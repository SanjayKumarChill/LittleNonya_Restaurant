from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.admin_content import MediaUrl, RequiredMediaUrl

GalleryCategory = str


class GalleryTranslationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language_code: str = Field(min_length=2, max_length=10)
    alt_text: str = Field(min_length=1, max_length=300)
    caption: str | None = Field(default=None, max_length=500)


class GalleryTranslationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    language_code: str
    alt_text: str
    caption: str | None = None


class AdminGalleryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    restaurant_id: UUID | None = None
    image_url: RequiredMediaUrl
    alt_text: str | None = Field(default=None, max_length=300)
    category_code: str = Field(default="other", pattern=r"^(room|kitchen|dish|brand|event|other)$")
    sort_order: int = Field(default=0, ge=0)
    is_published: bool = True
    translations: list[GalleryTranslationInput] = Field(default_factory=list, max_length=10)


class AdminGalleryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    restaurant_id: UUID | None = None
    image_url: MediaUrl = None
    alt_text: str | None = Field(default=None, max_length=300)
    category_code: str | None = Field(default=None, pattern=r"^(room|kitchen|dish|brand|event|other)$")
    sort_order: int | None = Field(default=None, ge=0)
    is_published: bool | None = None
    translations: list[GalleryTranslationInput] | None = Field(default=None, max_length=10)


class AdminGalleryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    restaurant_id: UUID | None
    image_url: str
    alt_text: str | None
    category_code: str
    sort_order: int
    is_published: bool
    deleted_at: datetime | None = None
    translations: list[GalleryTranslationResponse] = Field(default_factory=list)
