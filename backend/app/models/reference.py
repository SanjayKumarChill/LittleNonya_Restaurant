from __future__ import annotations

from sqlalchemy import Boolean, CHAR, CheckConstraint, Index, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, ck, ix


class Currency(Base):
    __tablename__ = "currencies"

    currency_code: Mapped[str] = mapped_column(CHAR(3), primary_key=True)
    currency_name: Mapped[str] = mapped_column(String(80), nullable=False)
    minor_unit_digits: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    __table_args__ = (
        CheckConstraint("currency_code ~ '^[A-Z]{3}$'", name=ck("currency_code_iso_format")),
        CheckConstraint("minor_unit_digits BETWEEN 0 AND 4", name=ck("minor_unit_digits_range")),
        Index(ix("currencies_currency_name_lower_unique"), text("lower(currency_name)"), unique=True),
    )


class Language(Base):
    __tablename__ = "languages"

    language_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    __table_args__ = (
        CheckConstraint("language_code IN ('en', 'zh-Hans')", name=ck("language_code_allowed")),
        Index(ix("languages_display_name_lower_unique"), text("lower(display_name)"), unique=True),
    )
