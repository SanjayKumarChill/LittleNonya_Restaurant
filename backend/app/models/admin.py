from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, ck, fk, ix

if TYPE_CHECKING:
    from app.models.restaurant import Restaurant


class AdminRole(TimestampMixin, Base):
    __tablename__ = "admin_roles"

    role_code: Mapped[str] = mapped_column(String(32), primary_key=True)
    role_name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    users: Mapped[list[AdminUser]] = relationship(back_populates="role")
    role_permissions: Mapped[list[AdminRolePermission]] = relationship(
        back_populates="role", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        CheckConstraint("role_code ~ '^[a-z][a-z0-9_]{2,31}$'", name=ck("role_code_format")),
        Index(ix("admin_roles_role_name_lower_unique"), text("lower(role_name)"), unique=True),
    )


class AdminPermission(Base):
    __tablename__ = "admin_permissions"

    permission_code: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)

    role_permissions: Mapped[list[AdminRolePermission]] = relationship(
        back_populates="permission", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        CheckConstraint("permission_code ~ '^[a-z][a-z0-9._-]{2,63}$'", name=ck("permission_code_format")),
    )


class AdminRolePermission(Base):
    __tablename__ = "admin_role_permissions"

    role_code: Mapped[str] = mapped_column(String(32), primary_key=True)
    permission_code: Mapped[str] = mapped_column(String(64), primary_key=True)

    role: Mapped[AdminRole] = relationship(back_populates="role_permissions")
    permission: Mapped[AdminPermission] = relationship(back_populates="role_permissions")

    __table_args__ = (
        ForeignKeyConstraint(["role_code"], ["admin_roles.role_code"], name=fk("admin_role_permissions_role_code_admin_roles"), ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["permission_code"],
            ["admin_permissions.permission_code"],
            name=fk("admin_role_permissions_permission_code_admin_permissions"),
            ondelete="CASCADE",
        ),
    )


class AdminUser(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "admin_users"

    username: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_code: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    role: Mapped[AdminRole] = relationship(back_populates="users")
    sessions: Mapped[list[AdminSession]] = relationship(back_populates="admin_user")
    password_reset_tokens: Mapped[list[AdminPasswordResetToken]] = relationship(back_populates="admin_user")
    audit_logs: Mapped[list[AdminAuditLog]] = relationship(back_populates="admin_user")

    __table_args__ = (
        ForeignKeyConstraint(["role_code"], ["admin_roles.role_code"], name=fk("admin_users_role_code_admin_roles"), ondelete="RESTRICT"),
        CheckConstraint("password_hash LIKE '$argon2id$%' AND char_length(password_hash) BETWEEN 20 AND 255", name=ck("password_hash_argon2id")),
        CheckConstraint("failed_login_count >= 0", name=ck("failed_login_count_non_negative")),
        CheckConstraint("locked_until IS NULL OR locked_until > created_at", name=ck("locked_until_after_created")),
        Index(ix("admin_users_username_active_lower"), text("lower(username)"), unique=True, postgresql_where=text("is_active = true")),
        Index(ix("admin_users_email_active_lower"), text("lower(email)"), unique=True, postgresql_where=text("is_active = true")),
        Index(ix("admin_users_role_active"), "role_code", "is_active"),
        Index(ix("admin_users_last_login_at"), "last_login_at"),
    )


class AdminSession(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "admin_sessions"

    admin_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    session_token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    admin_user: Mapped[AdminUser] = relationship(back_populates="sessions")

    __table_args__ = (
        ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], name=fk("admin_sessions_admin_user_id_admin_users"), ondelete="RESTRICT"),
        CheckConstraint("session_token_hash ~ '^[0-9a-f]{64}$'", name=ck("session_token_hash_hex")),
        CheckConstraint("expires_at > created_at", name=ck("expires_after_created")),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at", name=ck("revoked_after_created")),
        Index(ix("admin_sessions_session_token_hash"), "session_token_hash", unique=True),
        Index(ix("admin_sessions_admin_user_created_at"), "admin_user_id", "created_at"),
        Index(ix("admin_sessions_expires_at_active"), "expires_at", postgresql_where=text("revoked_at IS NULL")),
        Index(ix("admin_sessions_admin_user_active"), "admin_user_id", postgresql_where=text("revoked_at IS NULL")),
    )


class AdminPasswordResetToken(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "admin_password_reset_tokens"

    admin_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    admin_user: Mapped[AdminUser] = relationship(back_populates="password_reset_tokens")

    __table_args__ = (
        ForeignKeyConstraint(
            ["admin_user_id"],
            ["admin_users.id"],
            name=fk("admin_password_reset_tokens_admin_user_id_admin_users"),
            ondelete="RESTRICT",
        ),
        CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name=ck("token_hash_hex")),
        CheckConstraint("expires_at > created_at", name=ck("expires_after_created")),
        CheckConstraint("used_at IS NULL OR used_at >= created_at", name=ck("used_after_created")),
        CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at", name=ck("revoked_after_created")),
        Index(ix("admin_password_reset_tokens_token_hash"), "token_hash", unique=True),
        Index(ix("admin_password_reset_tokens_admin_user_created_at"), "admin_user_id", desc("created_at")),
        Index(
            ix("admin_password_reset_tokens_admin_user_expires_at_active"),
            "admin_user_id",
            "expires_at",
            postgresql_where=text("used_at IS NULL AND revoked_at IS NULL"),
        ),
    )


class AdminRateLimitCounter(Base):
    """Durable atomic counter for authentication abuse controls.

    The key is a SHA-256 digest; raw IP addresses, emails, and reset tokens
    are never stored in this table.
    """

    __tablename__ = "admin_rate_limit_counters"

    key_hash: Mapped[str] = mapped_column(CHAR(64), primary_key=True)
    counter: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", default=0)
    window_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        CheckConstraint("key_hash ~ '^[0-9a-f]{64}$'", name=ck("key_hash_hex")),
        CheckConstraint("counter >= 0", name=ck("counter_non_negative")),
        CheckConstraint("expires_at > window_started_at", name=ck("expires_after_window_start")),
        Index(ix("admin_rate_limit_counters_expires_at"), "expires_at"),
    )


class AdminUserRestaurantScope(Base):
    """Explicit branch scope for administrators with no implicit role bypass."""

    __tablename__ = "admin_user_restaurant_scopes"

    admin_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    restaurant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))

    __table_args__ = (
        ForeignKeyConstraint(
            ["admin_user_id"], ["admin_users.id"],
            name=fk("admin_user_restaurant_scopes_admin_user_id_admin_users"), ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["restaurant_id"], ["restaurants.id"],
            name=fk("admin_user_restaurant_scopes_restaurant_id_restaurants"), ondelete="CASCADE",
        ),
        Index(ix("admin_user_restaurant_scopes_restaurant_active"), "restaurant_id", "is_active"),
    )


class AdminAuditLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "admin_audit_logs"

    admin_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    restaurant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    action_code: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    before_json: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    after_json: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))

    admin_user: Mapped[AdminUser | None] = relationship(back_populates="audit_logs")
    restaurant: Mapped[Restaurant | None] = relationship(back_populates="audit_logs")

    __table_args__ = (
        ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], name=fk("admin_audit_logs_admin_user_id_admin_users"), ondelete="SET NULL"),
        ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name=fk("admin_audit_logs_restaurant_id_restaurants"), ondelete="RESTRICT"),
        CheckConstraint("action_code ~ '^[a-z][a-z0-9._-]{2,63}$'", name=ck("action_code_format")),
        CheckConstraint("char_length(action_code) <= 64", name=ck("action_code_length")),
        CheckConstraint("char_length(entity_type) <= 64", name=ck("entity_type_length")),
        Index(ix("admin_audit_logs_created_at"), "created_at"),
        Index(ix("admin_audit_logs_admin_user_created_at"), "admin_user_id", "created_at"),
        Index(ix("admin_audit_logs_entity_created_at"), "entity_type", "entity_id", "created_at"),
        Index(ix("admin_audit_logs_restaurant_created_at"), "restaurant_id", "created_at"),
    )
