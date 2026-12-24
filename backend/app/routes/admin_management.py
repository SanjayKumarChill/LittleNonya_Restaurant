from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.models.admin import AdminPermission, AdminRole, AdminRolePermission
from app.schemas.admin_management import (
    AdminDashboardResponse,
    AdminPermissionResponse,
    AdminPermissionUpdateRequest,
    AdminRoleResponse,
    AdminRoleUpdateRequest,
    AdminScopesRequest,
    AdminScopesResponse,
    AdminUserResponse,
    AdminUserUpdateRequest,
    OpeningHoursAdminResponse,
    OpeningHoursReplaceRequest,
    PaginatedAdmins,
    PaginatedRestaurants,
    RestaurantCreateRequest,
    RestaurantResponse,
    RestaurantUpdateRequest,
    RolePermissionsRequest,
    RolePermissionsResponse,
    SocialLinkAdminResponse,
    SocialLinkCreateRequest,
    SocialLinkUpdateRequest,
)
from app.services.admin_auth import AdminPrincipal
from app.services.admin_management import (
    create_restaurant,
    create_restaurant_social_link,
    dashboard_counts,
    deactivate_restaurant,
    deactivate_restaurant_social_link,
    has_restaurant_scope,
    list_admin_scopes,
    list_admin_users,
    list_restaurant_opening_hours,
    list_restaurant_social_links,
    list_restaurants,
    replace_admin_scopes,
    replace_restaurant_opening_hours,
    replace_role_permissions,
    update_admin_user,
    update_permission,
    update_restaurant,
    update_restaurant_social_link,
    update_role,
)
from app.services.admin_rbac import require_permission, require_write_permission

router = APIRouter(prefix="/admin", tags=["admin management"])

_DASHBOARD = "dashboard.read"
_RESTAURANTS = "restaurant.manage"
_USERS = "admin.user.manage"
_RBAC = "admin.rbac.manage"


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="Administrative service temporarily unavailable")


def _not_found(detail: str = "Resource not found") -> HTTPException:
    return HTTPException(status_code=404, detail=detail)


async def _require_restaurant_scope(
    restaurant_id: UUID = Path(...),
    principal: AdminPrincipal = Depends(require_write_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> AdminPrincipal:
    if not await has_restaurant_scope(session, principal, restaurant_id):
        raise HTTPException(status_code=403, detail="Branch access is not permitted")
    return principal


@router.get("/dashboard", response_model=AdminDashboardResponse)
async def dashboard(
    principal: AdminPrincipal = Depends(require_permission(_DASHBOARD)),
    session: AsyncSession = Depends(get_db_session),
) -> AdminDashboardResponse:
    try:
        return AdminDashboardResponse(**await dashboard_counts(session, principal))
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/restaurants", response_model=PaginatedRestaurants)
async def restaurants(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    include_deleted: bool = False,
    search: str | None = Query(None, max_length=120),
    principal: AdminPrincipal = Depends(require_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedRestaurants:
    try:
        rows, total = await list_restaurants(session, principal, page=page, page_size=page_size, include_deleted=include_deleted, search=search)
        return PaginatedRestaurants(items=[RestaurantResponse.model_validate(row) for row in rows], page=page, page_size=page_size, total=total)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("/restaurants", response_model=RestaurantResponse, status_code=201)
async def create_restaurant_endpoint(
    request: Request,
    payload: RestaurantCreateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> RestaurantResponse:
    try:
        return RestaurantResponse.model_validate(await create_restaurant(session, request, principal, payload))
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Restaurant branch code conflicts with an existing branch") from exc
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.patch("/restaurants/{restaurant_id}", response_model=RestaurantResponse)
async def update_restaurant_endpoint(
    restaurant_id: UUID,
    request: Request,
    payload: RestaurantUpdateRequest,
    principal: AdminPrincipal = Depends(_require_restaurant_scope),
    session: AsyncSession = Depends(get_db_session),
) -> RestaurantResponse:
    try:
        restaurant = await update_restaurant(session, request, principal, restaurant_id, payload)
        if restaurant is None:
            raise _not_found("Restaurant not found")
        return RestaurantResponse.model_validate(restaurant)
    except HTTPException:
        raise
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Restaurant update conflicts with an existing value") from exc
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.delete("/restaurants/{restaurant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_restaurant_endpoint(
    restaurant_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(_require_restaurant_scope),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    try:
        if not await deactivate_restaurant(session, request, principal, restaurant_id):
            raise _not_found("Restaurant not found")
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/restaurants/{restaurant_id}/opening-hours", response_model=list[OpeningHoursAdminResponse])
async def get_restaurant_opening_hours_admin(
    restaurant_id: UUID,
    principal: AdminPrincipal = Depends(require_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> list[OpeningHoursAdminResponse]:
    try:
        if not await has_restaurant_scope(session, principal, restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        rows = await list_restaurant_opening_hours(session, restaurant_id)
        return [OpeningHoursAdminResponse.model_validate(row) for row in rows]
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.put("/restaurants/{restaurant_id}/opening-hours", response_model=list[OpeningHoursAdminResponse])
async def put_restaurant_opening_hours_admin(
    restaurant_id: UUID,
    request: Request,
    payload: OpeningHoursReplaceRequest,
    principal: AdminPrincipal = Depends(_require_restaurant_scope),
    session: AsyncSession = Depends(get_db_session),
) -> list[OpeningHoursAdminResponse]:
    try:
        rows = await replace_restaurant_opening_hours(session, request, principal, restaurant_id, payload)
        if rows is None:
            raise _not_found("Restaurant not found")
        return [OpeningHoursAdminResponse.model_validate(row) for row in rows]
    except HTTPException:
        raise
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Opening hours conflict with an existing schedule") from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.get("/restaurants/{restaurant_id}/social-links", response_model=list[SocialLinkAdminResponse])
async def get_restaurant_social_links_admin(
    restaurant_id: UUID,
    include_deleted: bool = False,
    principal: AdminPrincipal = Depends(require_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> list[SocialLinkAdminResponse]:
    try:
        if not await has_restaurant_scope(session, principal, restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        rows = await list_restaurant_social_links(session, restaurant_id, include_deleted=include_deleted)
        return [SocialLinkAdminResponse.model_validate(row) for row in rows]
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("/restaurants/{restaurant_id}/social-links", response_model=SocialLinkAdminResponse, status_code=201)
async def post_restaurant_social_link_admin(
    restaurant_id: UUID,
    request: Request,
    payload: SocialLinkCreateRequest,
    principal: AdminPrincipal = Depends(_require_restaurant_scope),
    session: AsyncSession = Depends(get_db_session),
) -> SocialLinkAdminResponse:
    try:
        row = await create_restaurant_social_link(session, request, principal, restaurant_id, payload)
        if row is None:
            raise _not_found("Restaurant not found")
        return SocialLinkAdminResponse.model_validate(row)
    except HTTPException:
        raise
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Social link platform already exists for this branch") from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.patch("/social-links/{link_id}", response_model=SocialLinkAdminResponse)
async def patch_social_link_admin(
    link_id: UUID,
    request: Request,
    payload: SocialLinkUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> SocialLinkAdminResponse:
    try:
        row = await update_restaurant_social_link(session, request, principal, link_id, payload)
        if row is None:
            raise _not_found("Social link not found")
        if row is False:
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        return SocialLinkAdminResponse.model_validate(row)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.delete("/social-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_link_admin(
    link_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_write_permission(_RESTAURANTS)),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    try:
        result = await deactivate_restaurant_social_link(session, request, principal, link_id)
        if result is None:
            raise _not_found("Social link not found")
        if result is False:
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.get("/users", response_model=PaginatedAdmins, dependencies=[Depends(require_permission(_USERS))])
async def users(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = Query(None, max_length=120),
    session: AsyncSession = Depends(get_db_session),
) -> PaginatedAdmins:
    try:
        rows, total = await list_admin_users(session, page=page, page_size=page_size, search=search)
        return PaginatedAdmins(items=[AdminUserResponse.model_validate(row) for row in rows], page=page, page_size=page_size, total=total)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.patch("/users/{admin_id}", response_model=AdminUserResponse)
async def update_user_endpoint(
    admin_id: UUID,
    request: Request,
    payload: AdminUserUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_USERS)),
    session: AsyncSession = Depends(get_db_session),
) -> AdminUserResponse:
    if admin_id == principal.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="The current administrator cannot deactivate the current account")
    try:
        user = await update_admin_user(session, request, principal, admin_id, payload)
        if user is None:
            raise _not_found("Administrator or active role not found")
        return AdminUserResponse.model_validate(user)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/users/{admin_id}/scopes", response_model=AdminScopesResponse)
async def get_user_scopes(
    admin_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    principal: AdminPrincipal = Depends(require_permission(_USERS)),
) -> AdminScopesResponse:
    try:
        scopes = await list_admin_scopes(session, admin_id)
        if scopes is None:
            raise _not_found("Administrator not found")
        return AdminScopesResponse(admin_user_id=admin_id, restaurant_ids=scopes)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.put("/users/{admin_id}/scopes", response_model=AdminScopesResponse)
async def set_user_scopes(
    admin_id: UUID,
    request: Request,
    payload: AdminScopesRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_USERS)),
    session: AsyncSession = Depends(get_db_session),
) -> AdminScopesResponse:
    try:
        scopes = await replace_admin_scopes(session, request, principal, admin_id, payload)
        if scopes is None:
            raise _not_found("Administrator or active restaurant not found")
        return AdminScopesResponse(admin_user_id=admin_id, restaurant_ids=scopes)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/roles", response_model=list[AdminRoleResponse], dependencies=[Depends(require_permission(_RBAC))])
async def roles(session: AsyncSession = Depends(get_db_session)) -> list[AdminRoleResponse]:
    rows = (await session.execute(select(AdminRole).order_by(AdminRole.role_code))).scalars().all()
    return [AdminRoleResponse.model_validate(row) for row in rows]


@router.patch("/roles/{role_code}", response_model=AdminRoleResponse)
async def update_role_endpoint(
    role_code: str,
    request: Request,
    payload: AdminRoleUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_RBAC)),
    session: AsyncSession = Depends(get_db_session),
) -> AdminRoleResponse:
    try:
        role = await update_role(session, request, principal, role_code, payload)
        if role is None:
            raise _not_found("Role not found")
        return AdminRoleResponse.model_validate(role)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/permissions", response_model=list[AdminPermissionResponse], dependencies=[Depends(require_permission(_RBAC))])
async def permissions(session: AsyncSession = Depends(get_db_session)) -> list[AdminPermissionResponse]:
    rows = (await session.execute(select(AdminPermission).order_by(AdminPermission.permission_code))).scalars().all()
    return [AdminPermissionResponse.model_validate(row) for row in rows]


@router.patch("/permissions/{permission_code}", response_model=AdminPermissionResponse)
async def update_permission_endpoint(
    permission_code: str,
    request: Request,
    payload: AdminPermissionUpdateRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_RBAC)),
    session: AsyncSession = Depends(get_db_session),
) -> AdminPermissionResponse:
    try:
        permission = await update_permission(session, request, principal, permission_code, payload)
        if permission is None:
            raise _not_found("Permission not found")
        return AdminPermissionResponse.model_validate(permission)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/roles/{role_code}/permissions", response_model=RolePermissionsResponse)
async def role_permissions(
    role_code: str,
    session: AsyncSession = Depends(get_db_session),
    principal: AdminPrincipal = Depends(require_permission(_RBAC)),
) -> RolePermissionsResponse:
    role = (await session.execute(select(AdminRole.role_code).where(AdminRole.role_code == role_code))).first()
    if role is None:
        raise _not_found("Role not found")
    codes = (await session.execute(select(AdminRolePermission.permission_code).where(AdminRolePermission.role_code == role_code).order_by(AdminRolePermission.permission_code))).scalars().all()
    return RolePermissionsResponse(role_code=role_code, permission_codes=list(codes))


@router.put("/roles/{role_code}/permissions", response_model=RolePermissionsResponse)
async def set_role_permissions(
    role_code: str,
    request: Request,
    payload: RolePermissionsRequest,
    principal: AdminPrincipal = Depends(require_write_permission(_RBAC)),
    session: AsyncSession = Depends(get_db_session),
) -> RolePermissionsResponse:
    try:
        codes = await replace_role_permissions(session, request, principal, role_code, payload.permission_codes)
        if codes is None:
            raise _not_found("Role or active permission not found")
        return RolePermissionsResponse(role_code=role_code, permission_codes=codes)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
