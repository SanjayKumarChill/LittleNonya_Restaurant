from __future__ import annotations

import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, ck, fk, ix, uq

if TYPE_CHECKING:
    from app.models.reference import Currency, Language
    from app.models.restaurant import Restaurant


class SpecialCollection(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "special_collections"

    collection_code: Mapped[str] = mapped_column(String(48), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)

    translations: Mapped[list[SpecialCollectionTranslation]] = relationship(
        back_populates="collection", cascade="all, delete-orphan", passive_deletes=True
    )
    items: Mapped[list[SpecialItem]] = relationship(back_populates="collection")

    __table_args__ = (
        CheckConstraint("collection_code ~ '^[a-z0-9][a-z0-9-]{1,46}$'", name=ck("collection_code_format")),
        CheckConstraint("end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name=ck("date_range")),
        CheckConstraint("sort_order >= 0", name=ck("sort_order_non_negative")),
        CheckConstraint("deleted_at IS NULL OR is_active = false", name=ck("deleted_requires_inactive")),
        Index(ix("special_collections_collection_code_active_lower"), text("lower(collection_code)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
        Index(ix("special_collections_active_dates_sort"), "is_active", "start_date", "end_date", "sort_order"),
    )


class SpecialCollectionTranslation(TimestampMixin, Base):
    __tablename__ = "special_collection_translations"

    collection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    collection: Mapped[SpecialCollection] = relationship(back_populates="translations")
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["collection_id"], ["special_collections.id"], name=fk("sct_collection_id_special_collections"), ondelete="CASCADE"),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("special_collection_translations_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("char_length(trim(title)) BETWEEN 1 AND 160", name=ck("title_length")),
        CheckConstraint("description IS NULL OR char_length(trim(description)) <= 2000", name=ck("description_length")),
        Index(ix("sct_collection_language_title_lower"), "collection_id", "language_code", text("lower(title)"), unique=True),
    )


class SpecialItem(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "special_items"

    collection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    item_code: Mapped[str] = mapped_column(String(64), nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_price: Mapped[object | None] = mapped_column(Numeric(10, 2), nullable=True)
    default_currency_code: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    availability_status: Mapped[str] = mapped_column(String(24), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    collection: Mapped[SpecialCollection] = relationship(back_populates="items")
    translations: Mapped[list[SpecialItemTranslation]] = relationship(
        back_populates="special_item", cascade="all, delete-orphan", passive_deletes=True
    )
    prices: Mapped[list[SpecialItemPrice]] = relationship(back_populates="special_item")
    availability: Mapped[list[SpecialItemAvailability]] = relationship(back_populates="special_item")
    default_currency: Mapped[Currency | None] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["collection_id"], ["special_collections.id"], name=fk("special_items_collection_id_special_collections"), ondelete="RESTRICT"),
        ForeignKeyConstraint(["default_currency_code"], ["currencies.currency_code"], name=fk("special_items_default_currency_code_currencies"), ondelete="RESTRICT"),
        CheckConstraint("item_code ~ '^[a-z0-9][a-z0-9-]{1,62}$'", name=ck("item_code_format")),
        CheckConstraint("default_price IS NULL OR default_price > 0", name=ck("default_price_positive")),
        CheckConstraint(
            "(default_price IS NULL AND default_currency_code IS NULL) OR (default_price IS NOT NULL AND default_currency_code IS NOT NULL)",
            name=ck("default_price_currency_pair"),
        ),
        CheckConstraint("availability_status IN ('available', 'unavailable', 'on_request', 'discontinued')", name=ck("availability_status_allowed")),
        CheckConstraint("sort_order >= 0", name=ck("sort_order_non_negative")),
        CheckConstraint("image_url IS NULL OR image_url ~ '^https://'", name=ck("image_url_https")),
        CheckConstraint("deleted_at IS NULL OR availability_status = 'discontinued'", name=ck("deleted_requires_discontinued")),
        Index(ix("special_items_item_code_active_lower"), text("lower(item_code)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
        Index(ix("special_items_collection_sort_order"), "collection_id", "sort_order", postgresql_where=text("deleted_at IS NULL")),
        Index(ix("special_items_availability_sort_order"), "availability_status", "sort_order"),
    )


class SpecialItemTranslation(TimestampMixin, Base):
    __tablename__ = "special_item_translations"

    special_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    special_item: Mapped[SpecialItem] = relationship(back_populates="translations")
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["special_item_id"], ["special_items.id"], name=fk("special_item_translations_special_item_id_special_items"), ondelete="CASCADE"),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("special_item_translations_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("char_length(trim(name)) BETWEEN 1 AND 160", name=ck("name_length")),
        CheckConstraint("description IS NULL OR char_length(trim(description)) <= 2000", name=ck("description_length")),
        Index(ix("special_item_translations_item_language_name_lower"), "special_item_id", "language_code", text("lower(name)"), unique=True),
    )


class SpecialItemPrice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "special_item_prices"

    special_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    currency_code: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    price: Mapped[object] = mapped_column(Numeric(10, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    special_item: Mapped[SpecialItem] = relationship(back_populates="prices")
    restaurant: Mapped[Restaurant] = relationship(
        back_populates="special_item_prices",
        foreign_keys=[restaurant_id],
        primaryjoin="SpecialItemPrice.restaurant_id == Restaurant.id",
    )
    currency: Mapped[Currency] = relationship(
        foreign_keys=[currency_code],
        primaryjoin="SpecialItemPrice.currency_code == Currency.currency_code",
        viewonly=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(["special_item_id"], ["special_items.id"], name=fk("special_item_prices_special_item_id_special_items"), ondelete="RESTRICT"),
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("special_item_prices_restaurant_id_restaurants"), ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["restaurant_id", "currency_code"],
            ["restaurants.id", "restaurants.currency_code"],
            name=fk("special_item_prices_restaurant_currency_restaurants"),
            ondelete="RESTRICT",
        ),
        CheckConstraint("price > 0", name=ck("price_positive")),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from", name=ck("effective_date_range")),
        UniqueConstraint("special_item_id", "restaurant_id", "currency_code", "effective_from", name=uq("special_item_price_effective_from")),
        Index(ix("special_item_prices_restaurant_currency_active_from"), "restaurant_id", "currency_code", "is_active", "effective_from"),
        Index(ix("special_item_prices_item_restaurant_effective"), "special_item_id", "restaurant_id", "effective_from"),
    )


class SpecialItemAvailability(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "special_item_availability"

    special_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    special_item: Mapped[SpecialItem] = relationship(back_populates="availability")
    restaurant: Mapped[Restaurant] = relationship(back_populates="special_item_availability")

    __table_args__ = (
        ForeignKeyConstraint(["special_item_id"], ["special_items.id"], name=fk("special_item_availability_special_item_id_special_items"), ondelete="RESTRICT"),
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("special_item_availability_restaurant_id_restaurants"), ondelete="RESTRICT"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from", name=ck("effective_date_range")),
        CheckConstraint("reason_code IS NULL OR reason_code ~ '^[a-z][a-z0-9_-]{1,38}$'", name=ck("reason_code_format")),
        UniqueConstraint("special_item_id", "restaurant_id", "effective_from", name=uq("special_item_availability_effective_from")),
        Index(ix("special_item_availability_restaurant_available_from"), "restaurant_id", "is_available", "effective_from"),
        Index(ix("special_item_availability_item_restaurant_effective"), "special_item_id", "restaurant_id", "effective_from"),
    )
