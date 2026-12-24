from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKeyConstraint, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, ck, fk, ix

if TYPE_CHECKING:
    from app.models.reference import Language
    from app.models.restaurant import Restaurant


class GalleryImage(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "gallery_images"

    restaurant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    image_url: Mapped[str] = mapped_column(Text, nullable=False)
    alt_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_code: Mapped[str] = mapped_column(String(32), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false", default=False)

    restaurant: Mapped[Restaurant | None] = relationship(back_populates="gallery_images")
    translations: Mapped[list[GalleryImageTranslation]] = relationship(
        back_populates="gallery_image", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("gallery_images_restaurant_id_restaurants"), ondelete="RESTRICT"),
        CheckConstraint("image_url ~ '^https://'", name=ck("image_url_https")),
        CheckConstraint("char_length(image_url) <= 2048", name=ck("image_url_length")),
        CheckConstraint("category_code IN ('room', 'kitchen', 'dish', 'brand', 'event', 'other')", name=ck("category_code_allowed")),
        CheckConstraint("sort_order >= 0", name=ck("sort_order_non_negative")),
        CheckConstraint("alt_text IS NULL OR char_length(trim(alt_text)) <= 300", name=ck("alt_text_length")),
        CheckConstraint("deleted_at IS NULL OR is_published = false", name=ck("deleted_requires_unpublished")),
        Index(ix("gallery_images_restaurant_category_sort_published"), "restaurant_id", "category_code", "sort_order", postgresql_where=text("is_published = true AND deleted_at IS NULL")),
        Index(ix("gallery_images_category_published_sort"), "category_code", "is_published", "sort_order"),
        Index(ix("gallery_images_shared_brand"), "restaurant_id", postgresql_where=text("restaurant_id IS NULL")),
    )


class GalleryImageTranslation(TimestampMixin, Base):
    __tablename__ = "gallery_image_translations"

    gallery_image_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    alt_text: Mapped[str] = mapped_column(Text, nullable=False)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)

    gallery_image: Mapped[GalleryImage] = relationship(back_populates="translations")
    language: Mapped[Language] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(["gallery_image_id"], ["gallery_images.id"], name=fk("gallery_image_translations_gallery_image_id_gallery_images"), ondelete="CASCADE"),
        ForeignKeyConstraint(["language_code"], ["languages.language_code"], name=fk("gallery_image_translations_language_code_languages"), ondelete="RESTRICT"),
        CheckConstraint("char_length(trim(alt_text)) BETWEEN 1 AND 300", name=ck("alt_text_length")),
        CheckConstraint("caption IS NULL OR char_length(trim(caption)) <= 500", name=ck("caption_length")),
    )
