from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.social import SocialLink


async def list_public_social_links(
    session: AsyncSession,
    restaurant_id: UUID,
) -> list[SocialLink]:
    result = await session.execute(
        select(SocialLink)
        .where(
            SocialLink.restaurant_id == restaurant_id,
            SocialLink.is_active.is_(True),
            SocialLink.deleted_at.is_(None),
        )
        .order_by(SocialLink.sort_order, SocialLink.platform, SocialLink.id)
    )
    return list(result.scalars().all())
