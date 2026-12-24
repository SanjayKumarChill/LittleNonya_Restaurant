from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import Request
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import (
    AdminAuditLog,
    AdminPermission,
    AdminRole,
    AdminRolePermission,
    AdminUser,
    AdminUserRestaurantScope,
)
from app.models.enquiry import Enquiry, Feedback
from app.models.restaurant import Restaurant, RestaurantOpeningHours
from app.models.social import SocialLink
from app.schemas.admin_management import (
    AdminScopesRequest,
    AdminPermissionUpdateRequest,
    AdminRoleUpdateRequest,
    AdminUserUpdateRequest,
    OpeningHoursReplaceRequest,
    RestaurantCreateRequest,
    RestaurantUpdateRequest,
    SocialLinkCreateRequest,
    SocialLinkUpdateRequest,
)
from app.services.admin_auth import AdminPrincipal, _request_ip


def _audit(request: Request, principal: AdminPrincipal, action: str, entity_id: UUID | str, outcome: str) -> AdminAuditLog:
    user_agent = request.headers.get("user-agent")
    return AdminAuditLog(
        admin_user_id=principal.id,
        action_code=action,
        entity_type="admin_management",
        entity_id=entity_id if isinstance(entity_id, UUID) else None,
        after_json={"outcome": outcome},
        ip_address=_request_ip(request),
        user_agent=user_agent[:1024] if user_agent else None,
    )


async def has_restaurant_scope(session: AsyncSession, principal: AdminPrincipal, restaurant_id: UUID) -> bool:
    result = await session.execute(
        select(AdminUserRestaurantScope.admin_user_id).where(
            AdminUserRestaurantScope.admin_user_id == principal.id,
            AdminUserRestaurantScope.restaurant_id == restaurant_id,
            AdminUserRestaurantScope.is_active.is_(True),
        )
    )
    return result.first() is not None


async def dashboard_counts(session: AsyncSession, principal: AdminPrincipal | None = None) -> dict[str, int]:
    values: dict[str, int] = {}
    scoped_restaurants = None
    if principal is not None:
        scoped_restaurants = select(AdminUserRestaurantScope.restaurant_id).where(
            AdminUserRestaurantScope.admin_user_id == principal.id,
            AdminUserRestaurantScope.is_active.is_(True),
        )
    for key, model, predicate in (
        ("active_restaurants", Restaurant, (Restaurant.is_active.is_(True), Restaurant.deleted_at.is_(None))),
        ("active_admin_users", AdminUser, (AdminUser.is_active.is_(True),)),
        ("active_roles", AdminRole, (AdminRole.is_active.is_(True),)),
        ("active_permissions", AdminPermission, (AdminPermission.is_active.is_(True),)),
        ("pending_enquiries", Enquiry, (Enquiry.status == "pending",)),
        ("unreviewed_feedback", Feedback, (Feedback.publication_status == "hidden",)),
    ):
        if scoped_restaurants is not None and model in (Restaurant, Enquiry, Feedback):
            predicate = (*predicate, Restaurant.id.in_(scoped_restaurants) if model is Restaurant else model.restaurant_id.in_(scoped_restaurants))
        values[key] = int((await session.execute(select(func.count()).select_from(model).where(*predicate))).scalar_one())
    return values


async def list_restaurants(session: AsyncSession, principal: AdminPrincipal | None = None, *, page: int, page_size: int, include_deleted: bool, search: str | None):
    filters = [] if include_deleted else [Restaurant.deleted_at.is_(None)]
    if principal is not None:
        filters.append(Restaurant.id.in_(select(AdminUserRestaurantScope.restaurant_id).where(AdminUserRestaurantScope.admin_user_id == principal.id, AdminUserRestaurantScope.is_active.is_(True))))
    if search:
        term = f"%{search.strip()}%"
        filters.append((Restaurant.branch_name.ilike(term)) | (Restaurant.branch_code.ilike(term)) | (Restaurant.city.ilike(term)))
    total = int((await session.execute(select(func.count()).select_from(Restaurant).where(*filters))).scalar_one())
    rows = (await session.execute(
        select(Restaurant).where(*filters).order_by(Restaurant.branch_name.asc()).offset((page - 1) * page_size).limit(page_size)
    )).scalars().all()
    return list(rows), total


async def create_restaurant(session: AsyncSession, request: Request, principal: AdminPrincipal, payload: RestaurantCreateRequest) -> Restaurant:
    values = payload.model_dump()
    if values.get("google_maps_url") is not None:
        values["google_maps_url"] = str(values["google_maps_url"])
    restaurant = Restaurant(**values)
    session.add(restaurant)
    await session.flush()
    session.add(
        AdminUserRestaurantScope(
            admin_user_id=principal.id,
            restaurant_id=restaurant.id,
            is_active=True,
        )
    )
    session.add(_audit(request, principal, "restaurant.created", restaurant.id, "success"))
    await session.commit()
    await session.refresh(restaurant)
    return restaurant


async def update_restaurant(session: AsyncSession, request: Request, principal: AdminPrincipal, restaurant_id: UUID, payload: RestaurantUpdateRequest) -> Restaurant | None:
    restaurant = (await session.execute(select(Restaurant).where(Restaurant.id == restaurant_id))).scalar_one_or_none()
    if restaurant is None or restaurant.deleted_at is not None:
        return None
    values = payload.model_dump(exclude_unset=True)
    if "google_maps_url" in values and values["google_maps_url"] is not None:
        values["google_maps_url"] = str(values["google_maps_url"])
    for field, value in values.items():
        setattr(restaurant, field, value)
    session.add(_audit(request, principal, "restaurant.updated", restaurant_id, "success"))
    await session.commit()
    await session.refresh(restaurant)
    return restaurant


async def deactivate_restaurant(session: AsyncSession, request: Request, principal: AdminPrincipal, restaurant_id: UUID) -> bool:
    result = await session.execute(
        update(Restaurant).where(Restaurant.id == restaurant_id, Restaurant.deleted_at.is_(None)).values(is_active=False, deleted_at=datetime.now(timezone.utc)).returning(Restaurant.id)
    )
    if result.first() is None:
        return False
    session.add(_audit(request, principal, "restaurant.deactivated", restaurant_id, "success"))
    await session.commit()
    return True


async def list_admin_users(session: AsyncSession, *, page: int, page_size: int, search: str | None):
    filters = []
    if search:
        term = f"%{search.strip()}%"
        filters.extend(((AdminUser.username.ilike(term)) | (AdminUser.email.ilike(term)),))
    total = int((await session.execute(select(func.count()).select_from(AdminUser).where(*filters))).scalar_one())
    rows = (await session.execute(
        select(AdminUser).where(*filters).order_by(AdminUser.username.asc()).offset((page - 1) * page_size).limit(page_size)
    )).scalars().all()
    return list(rows), total


async def update_admin_user(session: AsyncSession, request: Request, principal: AdminPrincipal, admin_id: UUID, payload: AdminUserUpdateRequest) -> AdminUser | None:
    user = (await session.execute(select(AdminUser).where(AdminUser.id == admin_id))).scalar_one_or_none()
    if user is None:
        return None
    values = payload.model_dump(exclude_unset=True)
    if "role_code" in values:
        role_exists = (await session.execute(select(AdminRole.role_code).where(AdminRole.role_code == values["role_code"], AdminRole.is_active.is_(True)))).first()
        if role_exists is None:
            return None
    for field, value in values.items():
        setattr(user, field, value)
    session.add(_audit(request, principal, "admin_user.updated", admin_id, "success"))
    await session.commit()
    await session.refresh(user)
    return user


async def update_role(session: AsyncSession, request: Request, principal: AdminPrincipal, role_code: str, payload: AdminRoleUpdateRequest) -> AdminRole | None:
    role = (await session.execute(select(AdminRole).where(AdminRole.role_code == role_code))).scalar_one_or_none()
    if role is None:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(role, field, value)
    session.add(_audit(request, principal, "admin_role.updated", role_code, "success"))
    await session.commit()
    await session.refresh(role)
    return role


async def update_permission(session: AsyncSession, request: Request, principal: AdminPrincipal, permission_code: str, payload: AdminPermissionUpdateRequest) -> AdminPermission | None:
    permission = (await session.execute(select(AdminPermission).where(AdminPermission.permission_code == permission_code))).scalar_one_or_none()
    if permission is None:
        return None
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(permission, field, value)
    session.add(_audit(request, principal, "admin_permission.updated", permission_code, "success"))
    await session.commit()
    await session.refresh(permission)
    return permission


async def replace_role_permissions(session: AsyncSession, request: Request, principal: AdminPrincipal, role_code: str, permission_codes: list[str]) -> list[str] | None:
    role = (await session.execute(select(AdminRole).where(AdminRole.role_code == role_code))).scalar_one_or_none()
    if role is None:
        return None
    existing = set((await session.execute(select(AdminPermission.permission_code).where(AdminPermission.permission_code.in_(permission_codes), AdminPermission.is_active.is_(True)))).scalars().all())
    if existing != set(permission_codes):
        return None
    await session.execute(delete(AdminRolePermission).where(AdminRolePermission.role_code == role_code))
    for code in permission_codes:
        session.add(AdminRolePermission(role_code=role_code, permission_code=code))
    session.add(_audit(request, principal, "admin_role.permissions_replaced", role_code, "success"))
    await session.commit()
    return sorted(permission_codes)


async def replace_admin_scopes(session: AsyncSession, request: Request, principal: AdminPrincipal, admin_id: UUID, payload: AdminScopesRequest) -> list[UUID] | None:
    user_exists = (await session.execute(select(AdminUser.id).where(AdminUser.id == admin_id))).first()
    if user_exists is None:
        return None
    restaurant_ids = list(dict.fromkeys(payload.restaurant_ids))
    existing = set((await session.execute(select(Restaurant.id).where(Restaurant.id.in_(restaurant_ids), Restaurant.deleted_at.is_(None)))).scalars().all())
    if existing != set(restaurant_ids):
        return None
    await session.execute(delete(AdminUserRestaurantScope).where(AdminUserRestaurantScope.admin_user_id == admin_id))
    for restaurant_id in restaurant_ids:
        session.add(AdminUserRestaurantScope(admin_user_id=admin_id, restaurant_id=restaurant_id))
    session.add(_audit(request, principal, "admin_user.scopes_replaced", admin_id, "success"))
    await session.commit()
    return sorted(restaurant_ids, key=str)


async def list_admin_scopes(session: AsyncSession, admin_id: UUID) -> list[UUID] | None:
    if (await session.execute(select(AdminUser.id).where(AdminUser.id == admin_id))).first() is None:
        return None
    return list((await session.execute(
        select(AdminUserRestaurantScope.restaurant_id).where(
            AdminUserRestaurantScope.admin_user_id == admin_id,
            AdminUserRestaurantScope.is_active.is_(True),
        ).order_by(AdminUserRestaurantScope.restaurant_id)
    )).scalars().all())


async def list_restaurant_opening_hours(session: AsyncSession, restaurant_id: UUID) -> list[RestaurantOpeningHours]:
    return list((await session.execute(
        select(RestaurantOpeningHours)
        .where(RestaurantOpeningHours.restaurant_id == restaurant_id)
        .order_by(RestaurantOpeningHours.day_of_week.asc(), RestaurantOpeningHours.valid_from.desc())
    )).scalars().all())


async def replace_restaurant_opening_hours(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
    restaurant_id: UUID,
    payload: OpeningHoursReplaceRequest,
) -> list[RestaurantOpeningHours] | None:
    restaurant = (await session.execute(
        select(Restaurant.id).where(Restaurant.id == restaurant_id, Restaurant.deleted_at.is_(None))
    )).first()
    if restaurant is None:
        return None
    await session.execute(
        delete(RestaurantOpeningHours).where(RestaurantOpeningHours.restaurant_id == restaurant_id)
    )
    created: list[RestaurantOpeningHours] = []
    for item in payload.hours:
        row = RestaurantOpeningHours(restaurant_id=restaurant_id, **item.model_dump())
        session.add(row)
        created.append(row)
    session.add(_audit(request, principal, "restaurant.opening_hours.replaced", restaurant_id, "success"))
    await session.commit()
    return await list_restaurant_opening_hours(session, restaurant_id)


async def list_restaurant_social_links(
    session: AsyncSession,
    restaurant_id: UUID,
    *,
    include_deleted: bool = False,
) -> list[SocialLink]:
    stmt = select(SocialLink).where(SocialLink.restaurant_id == restaurant_id)
    if not include_deleted:
        stmt = stmt.where(SocialLink.deleted_at.is_(None))
    stmt = stmt.order_by(SocialLink.sort_order.asc(), SocialLink.platform.asc())
    return list((await session.execute(stmt)).scalars().all())


async def create_restaurant_social_link(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
    restaurant_id: UUID,
    payload: SocialLinkCreateRequest,
) -> SocialLink | None:
    restaurant = (await session.execute(
        select(Restaurant.id).where(Restaurant.id == restaurant_id, Restaurant.deleted_at.is_(None))
    )).first()
    if restaurant is None:
        return None
    existing = (await session.execute(
        select(SocialLink).where(
            SocialLink.restaurant_id == restaurant_id,
            SocialLink.platform == payload.platform,
        )
    )).scalar_one_or_none()
    if existing is not None and existing.deleted_at is not None:
        existing.url = str(payload.url)
        existing.is_active = payload.is_active
        existing.sort_order = payload.sort_order
        existing.deleted_at = None
        row = existing
    else:
        row = SocialLink(
            restaurant_id=restaurant_id,
            platform=payload.platform,
            url=str(payload.url),
            is_active=payload.is_active,
            sort_order=payload.sort_order,
        )
        session.add(row)
    await session.flush()
    session.add(_audit(request, principal, "restaurant.social_link.created", row.id, "success"))
    await session.commit()
    await session.refresh(row)
    return row


async def update_restaurant_social_link(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
    link_id: UUID,
    payload: SocialLinkUpdateRequest,
) -> SocialLink | None:
    row = (await session.execute(
        select(SocialLink).where(SocialLink.id == link_id, SocialLink.deleted_at.is_(None))
    )).scalar_one_or_none()
    if row is None:
        return None
    if not await has_restaurant_scope(session, principal, row.restaurant_id):
        return False  # type: ignore[return-value]
    values = payload.model_dump(exclude_unset=True)
    if "url" in values and values["url"] is not None:
        values["url"] = str(values["url"])
    for field, value in values.items():
        setattr(row, field, value)
    session.add(_audit(request, principal, "restaurant.social_link.updated", row.id, "success"))
    await session.commit()
    await session.refresh(row)
    return row


async def deactivate_restaurant_social_link(
    session: AsyncSession,
    request: Request,
    principal: AdminPrincipal,
    link_id: UUID,
) -> bool | None:
    row = (await session.execute(
        select(SocialLink).where(SocialLink.id == link_id, SocialLink.deleted_at.is_(None))
    )).scalar_one_or_none()
    if row is None:
        return None
    if not await has_restaurant_scope(session, principal, row.restaurant_id):
        return False
    row.is_active = False
    row.deleted_at = datetime.now(timezone.utc)
    session.add(_audit(request, principal, "restaurant.social_link.deactivated", row.id, "success"))
    await session.commit()
    return True
