import re
from datetime import date, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


LANGUAGE_CODES = {"en", "zh-Hans"}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean_text(value: str) -> str:
    return value.strip()


def _clean_optional_text(value: str | None) -> str | None:
    return value.strip() if value is not None else None


class EnquiryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    preferred_date: date | None = None
    preferred_time: time | None = None
    party_size: int | None = Field(default=None, ge=1, le=20)
    customer_message: str = Field(min_length=1, max_length=4000)
    preferred_contact_method: Literal["email", "phone", "whatsapp", "sms", "none"] = "email"
    language_code: str = Field(default="en", min_length=2, max_length=10)

    _strip_name = field_validator("customer_name", mode="before")(_clean_text)
    _strip_email = field_validator("email", mode="before")(_clean_text)
    _strip_phone = field_validator("phone", mode="before")(_clean_optional_text)
    _strip_message = field_validator("customer_message", mode="before")(_clean_text)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("email must be valid")
        return value

    @field_validator("language_code")
    @classmethod
    def validate_language_code(cls, value: str) -> str:
        if value not in LANGUAGE_CODES:
            raise ValueError("language_code is not supported")
        return value

    @model_validator(mode="after")
    def validate_preferred_datetime_pair(self) -> "EnquiryCreate":
        if (self.preferred_date is None) != (self.preferred_time is None):
            raise ValueError("preferred_date and preferred_time must be provided together")
        return self


class EnquirySubmissionResponse(BaseModel):
    id: UUID
    status: Literal["pending"]
    message: str = "Enquiry received for review; this is not a confirmed reservation."
