from uuid import UUID

from pydantic import BaseModel, ConfigDict, HttpUrl


class SocialLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    platform: str
    url: HttpUrl
    sort_order: int
