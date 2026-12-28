import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AdminLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=512)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = (value or "").strip().lower()
        if not EMAIL_PATTERN.fullmatch(normalized):
            raise ValueError("invalid email")
        return normalized


class AdminSafeResponse(BaseModel):
    id: UUID
    email: str
    username: str
    role_code: str
    permissions: list[str] = Field(default_factory=list)
    idle_timeout_seconds: int = 1800


class AdminLoginAdminResponse(BaseModel):
    id: UUID
    email: str
    username: str
    role_code: str


class AdminLoginResponse(BaseModel):
    message: str = "Authenticated"
    admin: AdminLoginAdminResponse
