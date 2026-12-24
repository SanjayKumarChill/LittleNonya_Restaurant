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


class MenuCategory(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "menu_categories"

    category_code: Mapped[str] = mapped_column(String(32), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    translations: Mapped[list[MenuCategoryTranslation]] = relationship(
        back_populates="category", cascade="all, delete-orphan", passive_deletes=True
    )
    items: Mapped[list[MenuItem]] = relationship(back_populates="category")

    __table_args__ = (
        CheckConstraint("category_code ~ '^[a-z][a-z0-9-]{1,30}$'", name=ck("category_code_format")),
        CheckConstraint("sort_order >= 0", name=ck("sort_order_non_negative")),
        CheckConstraint("deleted_at IS NULL OR is_active = false", name=ck("deleted_requires_inactive")),
        Index(ix("menu_categories_category_code_active_lower"), text("lower(category_code)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
        Index(ix("menu_categories_active_sort_order"), "is_active", "sort_order", postgresql_where=text("deleted_at IS NULL")),
    )


class MenuCategoryTranslation(TimestampMixin, Base):
    __tablename__ = "menu_category_translations"

    category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    category: Mapped[MenuCategory] = relationship(back_populates="translations")
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["category_id"], ["menu_categories.id"], name=fk("menu_category_translations_category_id_menu_categories"), ondelete="CASCADE"),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("menu_category_translations_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("char_length(trim(name)) BETWEEN 1 AND 120", name=ck("name_length")),
        CheckConstraint("description IS NULL OR char_length(trim(description)) <= 1000", name=ck("description_length")),
        Index(ix("menu_category_translations_category_language_name_lower"), "category_id", "language_code", text("lower(name)"), unique=True),
    )


class MenuItem(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "menu_items"

    item_code: Mapped[str] = mapped_column(String(64), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    availability_status: Mapped[str] = mapped_column(String(24), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)

    category: Mapped[MenuCategory] = relationship(back_populates="items")
    translations: Mapped[list[MenuItemTranslation]] = relationship(
        back_populates="item", cascade="all, delete-orphan", passive_deletes=True
    )
    prices: Mapped[list[MenuPrice]] = relationship(back_populates="menu_item")
    availability: Mapped[list[MenuItemAvailability]] = relationship(back_populates="menu_item")

    __table_args__ = (
        ForeignKeyConstraint(["category_id"], ["menu_categories.id"], name=fk("menu_items_category_id_menu_categories"), ondelete="RESTRICT"),
        CheckConstraint("item_code ~ '^[a-z0-9][a-z0-9-]{1,62}$'", name=ck("item_code_format")),
        CheckConstraint("availability_status IN ('active', 'temporarily_unavailable', 'discontinued')", name=ck("availability_status_allowed")),
        CheckConstraint("sort_order >= 0", name=ck("sort_order_non_negative")),
        CheckConstraint("image_url IS NULL OR image_url ~ '^https://'", name=ck("image_url_https")),
        CheckConstraint("deleted_at IS NULL OR availability_status = 'discontinued'", name=ck("deleted_requires_discontinued")),
        Index(ix("menu_items_item_code_active_lower"), text("lower(item_code)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
        Index(ix("menu_items_category_sort_order"), "category_id", "sort_order", postgresql_where=text("deleted_at IS NULL")),
        Index(ix("menu_items_availability_sort_order"), "availability_status", "sort_order"),
    )


class MenuItemTranslation(TimestampMixin, Base):
    __tablename__ = "menu_item_translations"

    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    item: Mapped[MenuItem] = relationship(back_populates="translations")
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["item_id"], ["menu_items.id"], name=fk("menu_item_translations_item_id_menu_items"), ondelete="CASCADE"),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("menu_item_translations_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("char_length(trim(name)) BETWEEN 1 AND 160", name=ck("name_length")),
        CheckConstraint("description IS NULL OR char_length(trim(description)) <= 2000", name=ck("description_length")),
        Index(ix("menu_item_translations_item_language_name_lower"), "item_id", "language_code", text("lower(name)"), unique=True),
    )


class MenuPrice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "menu_prices"

    menu_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    currency_code: Mapped[str] = mapped_column(CHAR(3), nullable=False)
    price: Mapped[object] = mapped_column(Numeric(10, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    menu_item: Mapped[MenuItem] = relationship(back_populates="prices")
    restaurant: Mapped[Restaurant] = relationship(
        back_populates="menu_prices",
        foreign_keys=[restaurant_id],
        primaryjoin="MenuPrice.restaurant_id == Restaurant.id",
    )
    currency: Mapped[Currency] = relationship(
        foreign_keys=[currency_code],
        primaryjoin="MenuPrice.currency_code == Currency.currency_code",
        viewonly=True,
    )

    __table_args__ = (
        ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], name=fk("menu_prices_menu_item_id_menu_items"), ondelete="RESTRICT"),
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("menu_prices_restaurant_id_restaurants"), ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["restaurant_id", "currency_code"],
            ["restaurants.id", "restaurants.currency_code"],
            name=fk("menu_prices_restaurant_currency_restaurants"),
            ondelete="RESTRICT",
        ),
        CheckConstraint("price > 0", name=ck("price_positive")),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from", name=ck("effective_date_range")),
        UniqueConstraint("menu_item_id", "restaurant_id", "currency_code", "effective_from", name=uq("menu_price_effective_from")),
        Index(ix("menu_prices_restaurant_currency_active_from"), "restaurant_id", "currency_code", "is_active", "effective_from"),
        Index(ix("menu_prices_item_restaurant_effective"), "menu_item_id", "restaurant_id", "effective_from", "effective_until"),
        Index(ix("menu_prices_effective_until_active"), "effective_until", postgresql_where=text("is_active = true")),
    )


class MenuItemAvailability(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "menu_item_availability"

    menu_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_until: Mapped[date | None] = mapped_column(Date, nullable=True)

    menu_item: Mapped[MenuItem] = relationship(back_populates="availability")
    restaurant: Mapped[Restaurant] = relationship(back_populates="menu_item_availability")

    __table_args__ = (
        ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], name=fk("menu_item_availability_menu_item_id_menu_items"), ondelete="RESTRICT"),
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("menu_item_availability_restaurant_id_restaurants"), ondelete="RESTRICT"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from", name=ck("effective_date_range")),
        CheckConstraint("reason_code IS NULL OR reason_code ~ '^[a-z][a-z0-9_-]{1,38}$'", name=ck("reason_code_format")),
        UniqueConstraint("menu_item_id", "restaurant_id", "effective_from", name=uq("menu_item_availability_effective_from")),
        Index(ix("menu_item_availability_restaurant_available_from"), "restaurant_id", "is_available", "effective_from"),
        Index(ix("menu_item_availability_item_restaurant_effective"), "menu_item_id", "restaurant_id", "effective_from"),
    )
