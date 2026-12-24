from uuid import UUID

from sqlalchemy import and_, case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.gallery import GalleryImage, GalleryImageTranslation
from app.models.restaurant import Restaurant


def _public_restaurant_exists(restaurant_id: UUID):
    return exists(
        select(Restaurant.id).where(
            Restaurant.id == restaurant_id,
            Restaurant.is_active.is_(True),
            Restaurant.deleted_at.is_(None),
        )
    )


def _gallery_query(
    restaurant_id: UUID,
    *,
    language: str,
    image_id: UUID | None = None,
):
    requested = aliased(GalleryImageTranslation)
    fallback = aliased(GalleryImageTranslation)
    stmt = (
        select(
            GalleryImage.id.label("id"),
            GalleryImage.restaurant_id.label("restaurant_id"),
            GalleryImage.image_url.label("image_url"),
            GalleryImage.category_code.label("category_code"),
            GalleryImage.sort_order.label("sort_order"),
            case(
                (requested.gallery_image_id.is_not(None), requested.language_code),
                (fallback.gallery_image_id.is_not(None), fallback.language_code),
                else_=None,
            ).label("language_code"),
            func.coalesce(requested.alt_text, fallback.alt_text, GalleryImage.alt_text).label("alt_text"),
            func.coalesce(requested.caption, fallback.caption).label("caption"),
        )
        .select_from(GalleryImage)
        .outerjoin(
            requested,
            and_(
                requested.gallery_image_id == GalleryImage.id,
                requested.language_code == language,
            ),
        )
        .outerjoin(
            fallback,
            and_(
                fallback.gallery_image_id == GalleryImage.id,
                fallback.language_code == "en",
            ),
        )
        .where(
            _public_restaurant_exists(restaurant_id),
            or_(GalleryImage.restaurant_id == restaurant_id, GalleryImage.restaurant_id.is_(None)),
            GalleryImage.is_published.is_(True),
            GalleryImage.deleted_at.is_(None),
        )
        .order_by(GalleryImage.category_code, GalleryImage.sort_order, GalleryImage.id)
    )
    if image_id is not None:
        stmt = stmt.where(GalleryImage.id == image_id)
    return stmt


async def list_public_gallery_images(
    session: AsyncSession,
    restaurant_id: UUID,
    *,
    language: str,
    limit: int,
    offset: int,
) -> list[dict]:
    result = await session.execute(
        _gallery_query(restaurant_id, language=language).limit(limit).offset(offset)
    )
    return [dict(row) for row in result.mappings().all()]


async def get_public_gallery_image(
    session: AsyncSession,
    restaurant_id: UUID,
    image_id: UUID,
    *,
    language: str,
) -> dict | None:
    result = await session.execute(
        _gallery_query(restaurant_id, language=language, image_id=image_id)
    )
    row = result.mappings().first()
    return dict(row) if row else None
