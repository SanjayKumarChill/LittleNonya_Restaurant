from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, ForeignKeyConstraint, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, ck, fk, ix, uq

if TYPE_CHECKING:
    from app.models.restaurant import Restaurant


class SocialLink(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "social_links"

    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)

    restaurant: Mapped[Restaurant] = relationship(back_populates="social_links")

    __table_args__ = (
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("social_links_restaurant_id_restaurants"), ondelete="RESTRICT"),
        CheckConstraint(
            "platform IN ('wechat', 'whatsapp', 'instagram', 'facebook', 'google_reviews', 'dianping', 'xiaohongshu', 'other')",
            name=ck("platform_allowed"),
        ),
        CheckConstraint("url ~ '^https://'", name=ck("url_https")),
        CheckConstraint("char_length(url) <= 2048", name=ck("url_length")),
        CheckConstraint("sort_order >= 0", name=ck("sort_order_non_negative")),
        UniqueConstraint("restaurant_id", "platform", name=uq("restaurant_platform")),
        CheckConstraint("deleted_at IS NULL OR is_active = false", name=ck("deleted_requires_inactive")),
        Index(ix("social_links_restaurant_platform_active"), "restaurant_id", "platform", unique=True, postgresql_where=text("deleted_at IS NULL")),
        Index(ix("social_links_restaurant_active_sort"), "restaurant_id", "is_active", "sort_order"),
    )
