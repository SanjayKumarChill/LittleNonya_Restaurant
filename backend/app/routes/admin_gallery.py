from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.models.admin import AdminAuditLog, AdminUserRestaurantScope
from app.models.gallery import GalleryImage, GalleryImageTranslation
from app.schemas.admin_gallery import (
    AdminGalleryCreateRequest,
    AdminGalleryResponse,
    AdminGalleryUpdateRequest,
)
from app.services.admin_auth import AdminPrincipal, _request_ip
from app.services.admin_management import has_restaurant_scope
from app.services.admin_rbac import require_any_permission, require_any_write_permission

router = APIRouter(prefix="/admin/gallery", tags=["admin gallery management"])


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="Gallery service temporarily unavailable")


def _audit(request: Request, principal: AdminPrincipal, action: str, entity_id: UUID, restaurant_id: UUID | None = None) -> AdminAuditLog:
    agent = request.headers.get("user-agent")
    return AdminAuditLog(
        admin_user_id=principal.id,
        restaurant_id=restaurant_id,
        action_code=action,
        entity_type="gallery",
        entity_id=entity_id,
        after_json={"outcome": "success"},
        ip_address=_request_ip(request),
        user_agent=agent[:1024] if agent else None,
    )


async def _attach_translations(session: AsyncSession, rows: list[GalleryImage]) -> list[dict]:
    if not rows:
        return []
    ids = [row.id for row in rows]
    tr_rows = (
        await session.execute(
            select(GalleryImageTranslation).where(GalleryImageTranslation.gallery_image_id.in_(ids))
        )
    ).scalars().all()
    by_id: dict[UUID, list[dict]] = {row.id: [] for row in rows}
    for tr in tr_rows:
        by_id.setdefault(tr.gallery_image_id, []).append({
            "language_code": tr.language_code,
            "alt_text": tr.alt_text,
            "caption": tr.caption,
        })
    out: list[dict] = []
    for row in rows:
        out.append({
            "id": row.id,
            "restaurant_id": row.restaurant_id,
            "image_url": row.image_url,
            "alt_text": row.alt_text,
            "category_code": row.category_code,
            "sort_order": row.sort_order,
            "is_published": row.is_published,
            "deleted_at": row.deleted_at,
            "translations": sorted(by_id.get(row.id, []), key=lambda item: item["language_code"]),
        })
    return out


async def _replace_translations(session: AsyncSession, image_id: UUID, values) -> None:
    await session.execute(
        delete(GalleryImageTranslation).where(GalleryImageTranslation.gallery_image_id == image_id)
    )
    for item in values:
        session.add(
            GalleryImageTranslation(
                gallery_image_id=image_id,
                language_code=item.language_code,
                alt_text=item.alt_text,
                caption=item.caption,
            )
        )


async def _merge_translations(session: AsyncSession, image_id: UUID, values) -> None:
    existing_rows = (
        await session.execute(
            select(GalleryImageTranslation).where(GalleryImageTranslation.gallery_image_id == image_id)
        )
    ).scalars().all()
    by_lang = {row.language_code: row for row in existing_rows}
    for item in values:
        current = by_lang.get(item.language_code)
        if current is None:
            session.add(
                GalleryImageTranslation(
                    gallery_image_id=image_id,
                    language_code=item.language_code,
                    alt_text=item.alt_text,
                    caption=item.caption,
                )
            )
        else:
            current.alt_text = item.alt_text
            current.caption = item.caption


@router.get("", response_model=list[AdminGalleryResponse])
async def list_gallery(
    restaurant_id: UUID | None = Query(default=None),
    category_code: str | None = Query(default=None),
    include_deleted: bool = False,
    principal: AdminPrincipal = Depends(require_any_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        if restaurant_id is not None and not await has_restaurant_scope(session, principal, restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")

        scoped_ids = select(AdminUserRestaurantScope.restaurant_id).where(
            AdminUserRestaurantScope.admin_user_id == principal.id,
            AdminUserRestaurantScope.is_active.is_(True),
        )
        stmt = select(GalleryImage).where(
            or_(GalleryImage.restaurant_id.is_(None), GalleryImage.restaurant_id.in_(scoped_ids))
        ).order_by(GalleryImage.category_code, GalleryImage.sort_order, GalleryImage.id)
        if restaurant_id is not None:
            stmt = stmt.where(or_(GalleryImage.restaurant_id == restaurant_id, GalleryImage.restaurant_id.is_(None)))
        if category_code:
            stmt = stmt.where(GalleryImage.category_code == category_code)
        if not include_deleted:
            stmt = stmt.where(GalleryImage.deleted_at.is_(None))
        rows = list((await session.execute(stmt)).scalars().all())
        return await _attach_translations(session, rows)
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.post("", response_model=AdminGalleryResponse, status_code=201)
async def create_gallery_image(
    request: Request,
    payload: AdminGalleryCreateRequest,
    principal: AdminPrincipal = Depends(require_any_write_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        if payload.restaurant_id is not None and not await has_restaurant_scope(session, principal, payload.restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        fallback_alt = payload.alt_text
        if not fallback_alt and payload.translations:
            fallback_alt = payload.translations[0].alt_text
        row = GalleryImage(
            restaurant_id=payload.restaurant_id,
            image_url=payload.image_url,
            alt_text=fallback_alt,
            category_code=payload.category_code,
            sort_order=payload.sort_order,
            is_published=payload.is_published,
        )
        session.add(row)
        await session.flush()
        if payload.translations:
            await _replace_translations(session, row.id, payload.translations)
        session.add(_audit(request, principal, "gallery.created", row.id, row.restaurant_id))
        await session.commit()
        await session.refresh(row)
        return (await _attach_translations(session, [row]))[0]
    except HTTPException:
        raise
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Gallery image conflicts with database constraints") from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.get("/{image_id}", response_model=AdminGalleryResponse)
async def get_gallery_image(
    image_id: UUID,
    principal: AdminPrincipal = Depends(require_any_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = (await session.execute(select(GalleryImage).where(GalleryImage.id == image_id))).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Gallery image not found")
        if row.restaurant_id is not None and not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        return (await _attach_translations(session, [row]))[0]
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.patch("/{image_id}", response_model=AdminGalleryResponse)
async def update_gallery_image(
    image_id: UUID,
    request: Request,
    payload: AdminGalleryUpdateRequest,
    principal: AdminPrincipal = Depends(require_any_write_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = (
            await session.execute(
                select(GalleryImage).where(GalleryImage.id == image_id, GalleryImage.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Gallery image not found")
        if row.restaurant_id is not None and not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")

        values = payload.model_dump(exclude_unset=True, exclude={"translations"})
        if "restaurant_id" in values and values["restaurant_id"] is not None:
            if not await has_restaurant_scope(session, principal, values["restaurant_id"]):
                raise HTTPException(status_code=403, detail="Branch access is not permitted")
        if "image_url" in values and values["image_url"] is None:
            values.pop("image_url")
        for field, value in values.items():
            setattr(row, field, value)
        if payload.translations is not None:
            await _merge_translations(session, row.id, payload.translations)
            if not row.alt_text and payload.translations:
                row.alt_text = payload.translations[0].alt_text
        session.add(_audit(request, principal, "gallery.updated", row.id, row.restaurant_id))
        await session.commit()
        await session.refresh(row)
        return (await _attach_translations(session, [row]))[0]
    except HTTPException:
        raise
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Gallery image update conflicts with database constraints") from exc
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_gallery_image(
    image_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_any_write_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = (
            await session.execute(
                select(GalleryImage).where(GalleryImage.id == image_id, GalleryImage.deleted_at.is_(None))
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Gallery image not found")
        if row.restaurant_id is not None and not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        await session.execute(
            update(GalleryImage)
            .where(GalleryImage.id == image_id)
            .values(is_published=False, deleted_at=datetime.now(timezone.utc))
        )
        session.add(_audit(request, principal, "gallery.deleted", row.id, row.restaurant_id))
        await session.commit()
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.post("/{image_id}/restore", response_model=AdminGalleryResponse)
async def restore_gallery_image(
    image_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_any_write_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = (
            await session.execute(select(GalleryImage).where(GalleryImage.id == image_id))
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Gallery image not found")
        if row.restaurant_id is not None and not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        row.deleted_at = None
        row.is_published = True
        session.add(_audit(request, principal, "gallery.restored", row.id, row.restaurant_id))
        await session.commit()
        await session.refresh(row)
        return (await _attach_translations(session, [row]))[0]
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc


@router.delete("/{image_id}/permanent", status_code=status.HTTP_204_NO_CONTENT)
async def delete_gallery_image_permanent(
    image_id: UUID,
    request: Request,
    principal: AdminPrincipal = Depends(require_any_write_permission("gallery.manage", "menu.manage")),
    session: AsyncSession = Depends(get_db_session),
):
    try:
        row = (
            await session.execute(select(GalleryImage).where(GalleryImage.id == image_id))
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Gallery image not found")
        if row.restaurant_id is not None and not await has_restaurant_scope(session, principal, row.restaurant_id):
            raise HTTPException(status_code=403, detail="Branch access is not permitted")
        await session.execute(
            delete(GalleryImageTranslation).where(GalleryImageTranslation.gallery_image_id == image_id)
        )
        await session.execute(delete(GalleryImage).where(GalleryImage.id == image_id))
        session.add(_audit(request, principal, "gallery.deleted_permanent", row.id, row.restaurant_id))
        await session.commit()
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        await session.rollback()
        raise _unavailable(exc) from exc
