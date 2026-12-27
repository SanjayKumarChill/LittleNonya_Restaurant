from __future__ import annotations

import re
from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class PageParams(BaseModel):
    page: int = Field(default=1, ge=1, le=100000)
    page_size: int = Field(default=25, ge=1, le=100)


class RestaurantCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    branch_name: str = Field(min_length=1, max_length=120)
    branch_code: str = Field(min_length=2, max_length=32, pattern=r"^[a-z0-9][a-z0-9-]{1,30}$")
    country_code: str = Field(pattern=r"^(CN|SG)$")
    city: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=10000)
    phone: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    currency_code: str = Field(pattern=r"^(CNY|SGD)$")
    timezone_name: str = Field(pattern=r"^Asia/(Shanghai|Singapore)$")
    google_maps_url: HttpUrl | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_branch_pairing(self) -> "RestaurantCreateRequest":
        expected = {"CN": ("CNY", "Asia/Shanghai"), "SG": ("SGD", "Asia/Singapore")}[self.country_code]
        if (self.currency_code, self.timezone_name) != expected:
            raise ValueError("currency and timezone must match country")
        if self.email is not None and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", self.email.strip()):
            raise ValueError("invalid restaurant email")
        return self


class RestaurantUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    branch_name: str | None = Field(default=None, min_length=1, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=10000)
    phone: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    email: str | None = Field(default=None, max_length=255)
    google_maps_url: HttpUrl | None = None
    is_active: bool | None = None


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
    is_active: bool
    deleted_at: datetime | None


class AdminDashboardResponse(BaseModel):
    active_restaurants: int
    active_admin_users: int
    active_roles: int
    active_permissions: int
    pending_enquiries: int
    unreviewed_feedback: int


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    email: str
    role_code: str
    is_active: bool
    last_login_at: datetime | None


class AdminUserUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_code: str | None = Field(default=None, min_length=3, max_length=32, pattern=r"^[a-z][a-z0-9_]{2,31}$")
    is_active: bool | None = None


class AdminRoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role_code: str
    role_name: str
    description: str | None
    is_active: bool


class AdminPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    permission_code: str
    description: str | None
    is_active: bool


class AdminRoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=10000)
    is_active: bool | None = None


class AdminPermissionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(default=None, max_length=10000)
    is_active: bool | None = None


class RolePermissionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    permission_codes: list[str] = Field(default_factory=list, max_length=200)

    @field_validator("permission_codes")
    @classmethod
    def validate_codes(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values) or any(not re.fullmatch(r"^[a-z][a-z0-9._-]{2,63}$", value) for value in values):
            raise ValueError("permission_codes must be unique valid permission codes")
        return values


class RolePermissionsResponse(BaseModel):
    role_code: str
    permission_codes: list[str]


class PaginatedRestaurants(BaseModel):
    items: list[RestaurantResponse]
    page: int
    page_size: int
    total: int


class PaginatedAdmins(BaseModel):
    items: list[AdminUserResponse]
    page: int
    page_size: int
    total: int


class AdminScopesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    restaurant_ids: list[UUID] = Field(default_factory=list, max_length=100)


class AdminScopesResponse(BaseModel):
    admin_user_id: UUID
    restaurant_ids: list[UUID]


class OpeningHoursItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day_of_week: int = Field(ge=1, le=7)
    opens_at: time | None = None
    closes_at: time | None = None
    closes_next_day: bool = False
    is_closed: bool = False
    valid_from: date
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_hours(self) -> "OpeningHoursItemInput":
        if self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("valid_until must not precede valid_from")
        if self.is_closed:
            if self.opens_at is not None or self.closes_at is not None:
                raise ValueError("closed day must not specify opens_at or closes_at")
        else:
            if self.opens_at is None or self.closes_at is None:
                raise ValueError("open day must specify opens_at and closes_at")
            if not self.closes_next_day and self.closes_at <= self.opens_at:
                raise ValueError("closes_at must be after opens_at unless closes_next_day is true")
        return self


class OpeningHoursReplaceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hours: list[OpeningHoursItemInput] = Field(default_factory=list, max_length=50)


class OpeningHoursAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    day_of_week: int
    opens_at: time | None
    closes_at: time | None
    closes_next_day: bool
    is_closed: bool
    valid_from: date
    valid_until: date | None


class SocialLinkCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: str = Field(pattern=r"^(wechat|whatsapp|instagram|facebook|google_reviews|dianping|xiaohongshu|other)$")
    url: HttpUrl
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)

    @field_validator("url")
    @classmethod
    def require_https(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https":
            raise ValueError("Social link URL must use https://")
        return value


class SocialLinkUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: HttpUrl | None = None
    is_active: bool | None = None
    sort_order: int | None = Field(default=None, ge=0)

    @field_validator("url")
    @classmethod
    def require_https(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is not None and value.scheme != "https":
            raise ValueError("Social link URL must use https://")
        return value


class SocialLinkAdminResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    platform: str
    url: str
    is_active: bool
    sort_order: int
    deleted_at: datetime | None = None
