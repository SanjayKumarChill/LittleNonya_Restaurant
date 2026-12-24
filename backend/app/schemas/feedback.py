from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.enquiry import LANGUAGE_CODES, _clean_optional_text, _clean_text


class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: str | None = Field(default=None, min_length=1, max_length=120)
    rating: int = Field(ge=1, le=5)
    feedback_message: str = Field(min_length=10, max_length=2000)
    visit_date: date | None = None
    language_code: str = Field(default="en", min_length=2, max_length=10)

    _strip_name = field_validator("customer_name", mode="before")(_clean_optional_text)
    _strip_message = field_validator("feedback_message", mode="before")(_clean_text)

    @field_validator("language_code")
    @classmethod
    def validate_language_code(cls, value: str) -> str:
        if value not in LANGUAGE_CODES:
            raise ValueError("language_code is not supported")
        return value


class FeedbackSubmissionResponse(BaseModel):
    id: UUID
    message: str = "Feedback received for moderation."
