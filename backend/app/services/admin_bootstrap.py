from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models.admin import (
    AdminPermission,
    AdminRole,
    AdminRolePermission,
    AdminUser,
    AdminUserRestaurantScope,
)
from app.models.reference import Currency, Language
from app.models.restaurant import Restaurant

ROLE_CODE = "owner"
LEGACY_SENTINEL_PASSWORD = "!disabled-env-password-only!"

DEFAULT_LANGUAGES: list[tuple[str, str]] = [
    ("en", "English"),
    ("zh-Hans", "Simplified Chinese"),
]
DEFAULT_CURRENCIES: list[tuple[str, str, int]] = [
    ("CNY", "Chinese Yuan", 2),
    ("SGD", "Singapore Dollar", 2),
]

PERMISSIONS: list[tuple[str, str]] = [
    ("dashboard.read", "Read administrative dashboard metrics"),
    ("restaurant.manage", "Manage restaurant branches, hours, and social links"),
    ("admin.user.manage", "Manage admin users and branch scopes"),
    ("admin.rbac.manage", "Manage admin roles and permissions"),
    ("menu.manage", "Manage menu categories, items, prices, and availability"),
    ("special.manage", "Manage special collections, items, prices, and availability"),
    ("gallery.manage", "Manage gallery images and captions"),
    ("inbox.manage", "Read and respond to branch enquiries and feedback"),
    ("site.content.manage", "Manage inline website copy overrides"),
]

_bootstrap_completed = False


async def ensure_admin_access(session: AsyncSession, email: str | None = None, *, force: bool = False) -> None:
    """Idempotently ensure reference rows, owner role, permissions, initial password hash, and branch scopes.

    Batched to minimize round trips over remote PostgreSQL connections and cached per process.
    Never overwrites an existing administrator's real password or email.
    """
    global _bootstrap_completed
    if _bootstrap_completed and not force:
        return

    dirty = False

    # 1. Reference languages
    existing_langs = set(
        (await session.execute(select(Language.language_code))).scalars().all()
    )
    for lang_code, display_name in DEFAULT_LANGUAGES:
        if lang_code not in existing_langs:
            session.add(Language(language_code=lang_code, display_name=display_name, is_active=True))
            dirty = True

    # 2. Reference currencies
    existing_currs = set(
        (await session.execute(select(Currency.currency_code))).scalars().all()
    )
    for curr_code, curr_name, minor in DEFAULT_CURRENCIES:
        if curr_code not in existing_currs:
            session.add(
                Currency(
                    currency_code=curr_code,
                    currency_name=curr_name,
                    minor_unit_digits=minor,
                    is_active=True,
                )
            )
            dirty = True

    # 3. Owner role
    role = (
        await session.execute(select(AdminRole).where(AdminRole.role_code == ROLE_CODE))
    ).scalar_one_or_none()
    if role is None:
        role = AdminRole(
            role_code=ROLE_CODE,
            role_name="Owner",
            description="Full access across managed branches",
            is_active=True,
        )
        session.add(role)
        dirty = True
        await session.flush()

    # 4. Permissions & owner links (single SELECT each)
    existing_perms = set(
        (await session.execute(select(AdminPermission.permission_code))).scalars().all()
    )
    existing_links = set(
        (
            await session.execute(
                select(AdminRolePermission.permission_code).where(
                    AdminRolePermission.role_code == ROLE_CODE
                )
            )
        ).scalars().all()
    )
    added_perms = False
    for code, desc in PERMISSIONS:
        if code not in existing_perms:
            session.add(AdminPermission(permission_code=code, description=desc, is_active=True))
            added_perms = True
            dirty = True
    if added_perms:
        await session.flush()
    for code, _ in PERMISSIONS:
        if code not in existing_links:
            session.add(AdminRolePermission(role_code=ROLE_CODE, permission_code=code))
            dirty = True

    # 5. Owner user & legacy sentinel password upgrade
    configured_password = settings.admin_password or ""
    owner_user = (
        await session.execute(
            select(AdminUser)
            .where(AdminUser.role_code == ROLE_CODE)
            .order_by(AdminUser.created_at.asc())
        )
    ).scalars().first()

    if owner_user is None and configured_password:
        bootstrap_email = (settings.admin_email or email or "").strip().lower()
        if bootstrap_email and "@" in bootstrap_email and "." in bootstrap_email.split("@")[-1]:
            owner_user = AdminUser(
                username="admin",
                email=bootstrap_email,
                password_hash=hash_password(configured_password),
                role_code=ROLE_CODE,
                is_active=True,
            )
            session.add(owner_user)
            dirty = True
            await session.flush()
    elif owner_user is not None and configured_password:
        if verify_password(LEGACY_SENTINEL_PASSWORD, owner_user.password_hash):
            owner_user.password_hash = hash_password(configured_password)
            dirty = True
        configured_email = (settings.admin_email or "").strip().lower()
        if configured_email and owner_user.email != configured_email:
            owner_user.email = configured_email
            dirty = True

    # 6. Branch scopes for owner
    if owner_user is not None:
        existing_scopes = set(
            (
                await session.execute(
                    select(AdminUserRestaurantScope.restaurant_id).where(
                        AdminUserRestaurantScope.admin_user_id == owner_user.id
                    )
                )
            ).scalars().all()
        )
        active_restaurants = (
            await session.execute(
                select(Restaurant.id).where(Restaurant.deleted_at.is_(None))
            )
        ).scalars().all()
        for restaurant_id in active_restaurants:
            if restaurant_id not in existing_scopes:
                session.add(
                    AdminUserRestaurantScope(
                        admin_user_id=owner_user.id,
                        restaurant_id=restaurant_id,
                        is_active=True,
                    )
                )
                dirty = True

    if dirty:
        await session.commit()
    _bootstrap_completed = True
