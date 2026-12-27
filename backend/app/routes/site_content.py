from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.services.admin_auth import AdminPrincipal
from app.services.admin_rbac import require_any_permission, require_any_write_permission
from app.services.site_content import delete_override, read_overrides, save_override
from app.services.site_settings import SETTING_KEYS, read_settings, save_settings

public_router = APIRouter(prefix="/site/overrides", tags=["site inline content"])
admin_router = APIRouter(prefix="/admin/site/overrides", tags=["admin site inline content"])
public_settings_router = APIRouter(prefix="/site/settings", tags=["site settings"])
admin_settings_router = APIRouter(prefix="/admin/site/settings", tags=["admin site settings"])


class OverrideEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=5000)
    zh: str | None = Field(default=None, max_length=5000)


class OverrideResponse(BaseModel):
    key: str
    text: str
    zh: str | None = None
    updated_at: str


class SiteSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dianping_url: str | None = Field(default=None, max_length=2048)
    map_query_zh: str | None = Field(default=None, max_length=500)
    map_amap_url: str | None = Field(default=None, max_length=2048)
    map_baidu_url: str | None = Field(default=None, max_length=2048)
    address_zh: str | None = Field(default=None, max_length=500)


@public_router.get("")
async def list_overrides(session: AsyncSession = Depends(get_db_session)) -> dict[str, dict[str, str]]:
    return await read_overrides(session)


@admin_router.put("/{key}", response_model=OverrideResponse)
async def put_override(
    key: str,
    payload: OverrideEntry,
    request: Request,
    principal: AdminPrincipal = Depends(
        require_any_write_permission("site.content.manage", "menu.manage", "restaurant.manage")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> OverrideResponse:
    try:
        entry = await save_override(session, key, payload.text, payload.zh)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return OverrideResponse(key=key, text=entry["text"], zh=entry.get("zh"), updated_at=entry["updated_at"])


@admin_router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_override(
    key: str,
    request: Request,
    principal: AdminPrincipal = Depends(
        require_any_write_permission("site.content.manage", "menu.manage", "restaurant.manage")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    try:
        deleted = await delete_override(session, key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Override not found")


@public_settings_router.get("")
async def list_site_settings(session: AsyncSession = Depends(get_db_session)) -> dict[str, str]:
    return await read_settings(session)


@admin_settings_router.get("")
async def admin_list_site_settings(
    principal: AdminPrincipal = Depends(
        require_any_permission("site.content.manage", "restaurant.manage")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    return await read_settings(session)


@admin_settings_router.put("")
async def update_site_settings(
    payload: SiteSettingsUpdate,
    principal: AdminPrincipal = Depends(
        require_any_write_permission("site.content.manage", "restaurant.manage")
    ),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    updates = {key: value for key, value in payload.model_dump(exclude_unset=True).items() if key in SETTING_KEYS and value is not None}
    for key, value in updates.items():
        if key.endswith("_url") and value and not value.startswith("https://"):
            raise HTTPException(status_code=400, detail="Links must start with https://")
    try:
        return await save_settings(session, updates)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
