from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.services.admin_auth import AdminPrincipal
from app.services.admin_rbac import require_any_write_permission
from app.services.site_content import delete_override, read_overrides, save_override

public_router = APIRouter(prefix="/site/overrides", tags=["site inline content"])
admin_router = APIRouter(prefix="/admin/site/overrides", tags=["admin site inline content"])


class OverrideEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=5000)
    zh: str | None = Field(default=None, max_length=5000)


class OverrideResponse(BaseModel):
    key: str
    text: str
    zh: str | None = None
    updated_at: str


@public_router.get("")
async def list_overrides() -> dict[str, dict[str, str]]:
    return read_overrides()


@admin_router.put("/{key}", response_model=OverrideResponse)
async def put_override(
    key: str,
    payload: OverrideEntry,
    request: Request,
    principal: AdminPrincipal = Depends(
        require_any_write_permission("site.content.manage", "menu.manage", "restaurant.manage")
    ),
) -> OverrideResponse:
    try:
        entry = save_override(key, payload.text, payload.zh)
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
) -> None:
    try:
        deleted = delete_override(key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Override not found")
