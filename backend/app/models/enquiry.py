from __future__ import annotations

import uuid
from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    String,
    Text,
    Time,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, ck, fk, ix

if TYPE_CHECKING:
    from app.models.reference import Language
    from app.models.restaurant import Restaurant


class Enquiry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "enquiries"

    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    data_region_code: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    preferred_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    preferred_time: Mapped[time | None] = mapped_column(Time(timezone=False), nullable=True)
    party_size: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    customer_message: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_contact_method: Mapped[str] = mapped_column(String(24), nullable=False)
    language_code: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(CHAR(64), nullable=True)

    restaurant: Mapped[Restaurant] = relationship(
        back_populates="enquiries",
        foreign_keys=[restaurant_id],
        primaryjoin="Enquiry.restaurant_id == Restaurant.id",
    )
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("enquiries_restaurant_id_restaurants"), ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["restaurant_id", "data_region_code"],
            ["restaurants.id", "restaurants.country_code"],
            name=fk("enquiries_restaurant_region_restaurants"),
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("enquiries_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("data_region_code IN ('CN', 'SG')", name=ck("data_region_code_allowed")),
        CheckConstraint("char_length(trim(customer_name)) BETWEEN 1 AND 120", name=ck("customer_name_length")),
        CheckConstraint("email ~ '^[^@[:space:]]+@[^@[:space:]]+\\.[^@[:space:]]+$'", name=ck("email_format")),
        CheckConstraint(
            "(preferred_date IS NULL AND preferred_time IS NULL) OR (preferred_date IS NOT NULL AND preferred_time IS NOT NULL)",
            name=ck("preferred_datetime_pair"),
        ),
        CheckConstraint("party_size IS NULL OR party_size BETWEEN 1 AND 20", name=ck("party_size_range")),
        CheckConstraint("char_length(trim(customer_message)) BETWEEN 1 AND 4000", name=ck("customer_message_length")),
        CheckConstraint("preferred_contact_method IN ('email', 'phone', 'whatsapp', 'sms', 'none')", name=ck("preferred_contact_method_allowed")),
        CheckConstraint("status IN ('pending', 'confirmed', 'declined', 'cancelled', 'completed')", name=ck("status_allowed")),
        CheckConstraint("admin_notes IS NULL OR char_length(trim(admin_notes)) <= 4000", name=ck("admin_notes_length")),
        CheckConstraint("dedupe_key IS NULL OR dedupe_key ~ '^[0-9a-f]{64}$'", name=ck("dedupe_key_hex")),
        Index(ix("enquiries_restaurant_status_created_at"), "restaurant_id", "status", "created_at"),
        Index(ix("enquiries_restaurant_preferred_datetime"), "restaurant_id", "preferred_date", "preferred_time"),
        Index(ix("enquiries_email"), "email"),
        Index(ix("enquiries_phone"), "phone", postgresql_where=text("phone IS NOT NULL")),
        Index(ix("enquiries_dedupe_restaurant_created_at"), "dedupe_key", "restaurant_id", "created_at"),
        Index(ix("enquiries_data_region_created_at"), "data_region_code", "created_at"),
    )


class Feedback(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "feedback"

    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    data_region_code: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    customer_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    feedback_message: Mapped[str] = mapped_column(Text, nullable=False)
    visit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    language_code: Mapped[str] = mapped_column(String(10), nullable=False)
    publication_status: Mapped[str] = mapped_column(String(24), nullable=False)
    admin_response: Mapped[str | None] = mapped_column(Text, nullable=True)

    restaurant: Mapped[Restaurant] = relationship(
        back_populates="feedback",
        foreign_keys=[restaurant_id],
        primaryjoin="Feedback.restaurant_id == Restaurant.id",
    )
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("feedback_restaurant_id_restaurants"), ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["restaurant_id", "data_region_code"],
            ["restaurants.id", "restaurants.country_code"],
            name=fk("feedback_restaurant_region_restaurants"),
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("feedback_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("data_region_code IN ('CN', 'SG')", name=ck("data_region_code_allowed")),
        CheckConstraint("rating BETWEEN 1 AND 5", name=ck("rating_range")),
        CheckConstraint("char_length(trim(feedback_message)) BETWEEN 10 AND 2000", name=ck("feedback_message_length")),
        CheckConstraint("customer_name IS NULL OR char_length(trim(customer_name)) BETWEEN 1 AND 120", name=ck("customer_name_length")),
        CheckConstraint("admin_response IS NULL OR char_length(trim(admin_response)) BETWEEN 1 AND 2000", name=ck("admin_response_length")),
        CheckConstraint("publication_status IN ('hidden', 'published', 'archived')", name=ck("publication_status_allowed")),
        Index(ix("feedback_restaurant_publication_created_at"), "restaurant_id", "publication_status", "created_at"),
        Index(ix("feedback_restaurant_rating_created_at"), "restaurant_id", "rating", "created_at"),
        Index(ix("feedback_visit_date"), "visit_date", postgresql_where=text("visit_date IS NOT NULL")),
        Index(ix("feedback_data_region_created_at"), "data_region_code", "created_at"),
    )
