from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, ck


class SiteOverride(TimestampMixin, Base):
    __tablename__ = "site_overrides"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    zh: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint("char_length(trim(key)) BETWEEN 1 AND 128", name=ck("key_length")),
        CheckConstraint("char_length(text) BETWEEN 1 AND 5000", name=ck("text_length")),
        CheckConstraint("zh IS NULL OR char_length(zh) <= 5000", name=ck("zh_length")),
    )


class SiteSetting(TimestampMixin, Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (
        CheckConstraint("char_length(trim(key)) BETWEEN 1 AND 64", name=ck("key_length")),
        CheckConstraint("char_length(value) <= 2048", name=ck("value_length")),
    )
