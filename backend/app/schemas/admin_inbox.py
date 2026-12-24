from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


EnquiryStatus = Literal["pending", "confirmed", "declined", "cancelled", "completed"]
FeedbackStatus = Literal["hidden", "published", "archived"]


class AdminEnquiryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    branch_name: str | None = None
    branch_code: str | None = None
    country_code: str | None = None
    customer_name: str
    email: str
    phone: str | None
    preferred_date: date | None
    preferred_time: time | None
    party_size: int | None
    customer_message: str
    preferred_contact_method: str
    language_code: str
    status: str
    admin_notes: str | None
    created_at: datetime
    updated_at: datetime


class AdminFeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    restaurant_id: UUID
    branch_name: str | None = None
    branch_code: str | None = None
    country_code: str | None = None
    customer_name: str | None
    rating: int
    feedback_message: str
    visit_date: date | None
    language_code: str
    publication_status: str
    admin_response: str | None
    created_at: datetime
    updated_at: datetime


class AdminInboxResponse(BaseModel):
    enquiries: list[AdminEnquiryResponse]
    feedback: list[AdminFeedbackResponse]


class EnquiryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: EnquiryStatus | None = None
    admin_notes: str | None = Field(default=None, max_length=4000)


class FeedbackUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publication_status: FeedbackStatus | None = None
    admin_response: str | None = Field(default=None, max_length=2000)
