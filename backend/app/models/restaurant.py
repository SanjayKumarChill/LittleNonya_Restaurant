from __future__ import annotations

import uuid
from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, ck, fk, ix, uq

if TYPE_CHECKING:
    from app.models.admin import AdminAuditLog
    from app.models.enquiry import Enquiry, Feedback
    from app.models.gallery import GalleryImage
    from app.models.menu import MenuItemAvailability, MenuPrice
    from app.models.social import SocialLink
    from app.models.special import SpecialItemAvailability, SpecialItemPrice


class Restaurant(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "restaurants"

    branch_name: Mapped[str] = mapped_column(String(120), nullable=False)
    branch_code: Mapped[str] = mapped_column(String(32), nullable=False)
    country_code: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    whatsapp: Mapped[str | None] = mapped_column(String(40), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    currency_code: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False)
    google_maps_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    opening_hours: Mapped[list[RestaurantOpeningHours]] = relationship(
        back_populates="restaurant",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    enquiries: Mapped[list[Enquiry]] = relationship(
        back_populates="restaurant",
        foreign_keys="Enquiry.restaurant_id",
        primaryjoin="Restaurant.id == Enquiry.restaurant_id",
    )
    feedback: Mapped[list[Feedback]] = relationship(
        back_populates="restaurant",
        foreign_keys="Feedback.restaurant_id",
        primaryjoin="Restaurant.id == Feedback.restaurant_id",
    )
    menu_prices: Mapped[list[MenuPrice]] = relationship(
        back_populates="restaurant",
        foreign_keys="MenuPrice.restaurant_id",
        primaryjoin="Restaurant.id == MenuPrice.restaurant_id",
    )
    menu_item_availability: Mapped[list[MenuItemAvailability]] = relationship(back_populates="restaurant")
    special_item_prices: Mapped[list[SpecialItemPrice]] = relationship(
        back_populates="restaurant",
        foreign_keys="SpecialItemPrice.restaurant_id",
        primaryjoin="Restaurant.id == SpecialItemPrice.restaurant_id",
    )
    special_item_availability: Mapped[list[SpecialItemAvailability]] = relationship(back_populates="restaurant")
    gallery_images: Mapped[list[GalleryImage]] = relationship(back_populates="restaurant")
    social_links: Mapped[list[SocialLink]] = relationship(back_populates="restaurant")
    audit_logs: Mapped[list[AdminAuditLog]] = relationship(back_populates="restaurant")

    __table_args__ = (
        UniqueConstraint("branch_code", name=uq("branch_code")),
        UniqueConstraint("id", "country_code", name=uq("restaurants_id_country_code")),
        UniqueConstraint("id", "currency_code", name=uq("restaurants_id_currency_code")),
        ForeignKeyConstraint(
            ["currency_code"],
            ["currencies.currency_code"],
            name=fk("restaurants_currency_code_currencies"),
            ondelete="RESTRICT",
        ),
        CheckConstraint("branch_code ~ '^[a-z0-9][a-z0-9-]{1,30}$'", name=ck("branch_code_format")),
        CheckConstraint("country_code IN ('CN', 'SG')", name=ck("country_code_allowed")),
        CheckConstraint(
            "(country_code = 'CN' AND timezone_name = 'Asia/Shanghai') OR "
            "(country_code = 'SG' AND timezone_name = 'Asia/Singapore')",
            name=ck("timezone_matches_country"),
        ),
        CheckConstraint(
            "(country_code = 'CN' AND currency_code = 'CNY') OR (country_code = 'SG' AND currency_code = 'SGD')",
            name=ck("currency_matches_country"),
        ),
        CheckConstraint(
            "email IS NULL OR char_length(trim(email)) BETWEEN 3 AND 255",
            name=ck("email_length"),
        ),
        CheckConstraint(
            "google_maps_url IS NULL OR google_maps_url ~ '^https://'",
            name=ck("google_maps_url_https"),
        ),
        CheckConstraint("deleted_at IS NULL OR is_active = false", name=ck("deleted_requires_inactive")),
        Index(ix("restaurants_branch_code_active_lower"), text("lower(branch_code)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
        Index(ix("restaurants_country_city_active"), "country_code", "city", "is_active", postgresql_where=text("deleted_at IS NULL")),
        Index(ix("restaurants_deleted_at"), "deleted_at"),
    )


class RestaurantOpeningHours(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "restaurant_opening_hours"

    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    opens_at: Mapped[time | None] = mapped_column(Time(timezone=False), nullable=True)
    closes_at: Mapped[time | None] = mapped_column(Time(timezone=False), nullable=True)
    closes_next_day: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", default=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", default=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    restaurant: Mapped[Restaurant] = relationship(back_populates="opening_hours")

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id"],
            ["restaurants.id"],
            name=fk("restaurant_opening_hours_restaurant_id_restaurants"),
            ondelete="CASCADE",
        ),
        CheckConstraint("day_of_week BETWEEN 1 AND 7", name=ck("day_of_week_range")),
        CheckConstraint("valid_until IS NULL OR valid_until >= valid_from", name=ck("valid_date_range")),
        CheckConstraint(
            "(is_closed = true AND opens_at IS NULL AND closes_at IS NULL) OR (is_closed = false AND opens_at IS NOT NULL AND closes_at IS NOT NULL)",
            name=ck("closed_state_matches_times"),
        ),
        CheckConstraint("closes_next_day = true OR closes_at > opens_at", name=ck("closing_after_opening_or_next_day")),
        UniqueConstraint(
            "restaurant_id",
            "day_of_week",
            "valid_from",
            "opens_at",
            "closes_at",
            name=uq("restaurant_day_period_times"),
        ),
        Index(ix("restaurant_opening_hours_restaurant_day_valid_from"), "restaurant_id", "day_of_week", "valid_from"),
        Index(ix("restaurant_opening_hours_open_days"), "restaurant_id", "is_closed", postgresql_where=text("is_closed = false")),
    )
