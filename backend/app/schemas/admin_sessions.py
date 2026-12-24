from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AdminSessionResponse(BaseModel):
    id: UUID
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    is_current: bool


class AdminSessionListResponse(BaseModel):
    sessions: list[AdminSessionResponse]


class RevokeOthersResponse(BaseModel):
    revoked_count: int
