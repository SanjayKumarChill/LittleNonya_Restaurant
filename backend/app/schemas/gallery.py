from uuid import UUID

from pydantic import BaseModel


class GalleryImageResponse(BaseModel):
    id: UUID
    restaurant_id: UUID | None
    image_url: str
    category_code: str
    sort_order: int
    language_code: str | None
    alt_text: str | None
    caption: str | None
