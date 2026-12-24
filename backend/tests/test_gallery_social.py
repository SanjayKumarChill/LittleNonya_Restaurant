from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.services.gallery import _gallery_query


RESTAURANT_ID = uuid4()
OTHER_RESTAURANT_ID = uuid4()
IMAGE_ID = uuid4()
OTHER_IMAGE_ID = uuid4()

GALLERY_IMAGE = {
    "id": IMAGE_ID,
    "restaurant_id": RESTAURANT_ID,
    "image_url": "https://cdn.example.com/gallery/room.jpg",
    "category_code": "room",
    "sort_order": 1,
    "language_code": "zh-Hans",
    "alt_text": "餐厅",
    "caption": "Dining room",
}
SHARED_IMAGE = {**GALLERY_IMAGE, "id": OTHER_IMAGE_ID, "restaurant_id": None}
SOCIAL_LINK = SimpleNamespace(
    id=uuid4(),
    platform="instagram",
    url="https://instagram.com/little.nonya",
    sort_order=1,
)


@pytest.mark.asyncio
async def test_gallery_listing_selects_language_and_preserves_order(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.gallery._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.gallery.list_public_gallery_images",
        new=AsyncMock(return_value=[GALLERY_IMAGE, SHARED_IMAGE]),
    ) as list_images:
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/gallery?language=zh-Hans&limit=10&offset=0"
        )
    assert response.status_code == 200
    assert response.json()[0]["alt_text"] == "餐厅"
    assert response.json()[1]["restaurant_id"] is None
    assert list_images.await_args.kwargs["language"] == "zh-Hans"


@pytest.mark.asyncio
async def test_gallery_detail_and_unknown_image(client: AsyncClient, api_prefix: str) -> None:
    service = AsyncMock(side_effect=[GALLERY_IMAGE, None])
    with patch("app.routes.gallery._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.gallery.get_public_gallery_image", new=service
    ):
        found = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/gallery/{IMAGE_ID}")
        missing = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/gallery/{OTHER_IMAGE_ID}")
    assert found.status_code == 200
    assert found.json()["image_url"] == GALLERY_IMAGE["image_url"]
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Gallery image not found"}


@pytest.mark.asyncio
async def test_gallery_other_branch_image_is_not_returned(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.gallery._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.gallery.get_public_gallery_image", new=AsyncMock(return_value=None)
    ) as get_image:
        response = await client.get(f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/gallery/{IMAGE_ID}")
    assert response.status_code == 404
    assert get_image.await_args.args[1] == OTHER_RESTAURANT_ID


@pytest.mark.asyncio
async def test_gallery_missing_translation_falls_back_to_base_alt_text(
    client: AsyncClient, api_prefix: str
) -> None:
    untranslated = {**GALLERY_IMAGE, "language_code": None, "alt_text": "Dining room", "caption": None}
    with patch("app.routes.gallery._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.gallery.get_public_gallery_image", new=AsyncMock(return_value=untranslated)
    ):
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/gallery/{IMAGE_ID}?language=zh-Hans"
        )
    assert response.status_code == 200
    assert response.json()["alt_text"] == "Dining room"
    assert response.json()["caption"] is None


@pytest.mark.asyncio
async def test_gallery_empty_and_database_error(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.gallery._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.gallery.list_public_gallery_images", new=AsyncMock(return_value=[])
    ):
        empty = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/gallery")
    assert empty.status_code == 200
    assert empty.json() == []

    with patch("app.routes.gallery._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.gallery.list_public_gallery_images",
        new=AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    ):
        failed = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/gallery")
    assert failed.status_code == 503
    assert failed.json() == {"detail": "Database temporarily unavailable"}


@pytest.mark.asyncio
async def test_social_link_listing_serializes_https_url_and_ordering(
    client: AsyncClient, api_prefix: str
) -> None:
    second = SimpleNamespace(
        id=uuid4(), platform="facebook", url="https://facebook.com/little.nonya", sort_order=2
    )
    with patch("app.routes.social._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.social.list_public_social_links", new=AsyncMock(return_value=[SOCIAL_LINK, second])
    ):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/social-links")
    assert response.status_code == 200
    assert response.json()[0]["url"] == SOCIAL_LINK.url
    assert [link["sort_order"] for link in response.json()] == [1, 2]


@pytest.mark.asyncio
async def test_social_empty_unknown_restaurant_and_database_error(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.social._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.social.list_public_social_links", new=AsyncMock(return_value=[])
    ):
        empty = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/social-links")
    assert empty.status_code == 200
    assert empty.json() == []

    from fastapi import HTTPException

    with patch(
        "app.routes.social._require_public_restaurant",
        new=AsyncMock(side_effect=HTTPException(status_code=404, detail="Restaurant not found")),
    ), patch("app.routes.social.list_public_social_links", new=AsyncMock()) as list_links:
        missing = await client.get(f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/social-links")
    assert missing.status_code == 404
    list_links.assert_not_awaited()

    with patch("app.routes.social._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.social.list_public_social_links",
        new=AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    ):
        failed = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/social-links")
    assert failed.status_code == 503


def test_gallery_query_enforces_publication_and_branch_scope() -> None:
    from sqlalchemy.dialects.postgresql import dialect

    sql = str(_gallery_query(RESTAURANT_ID, language="en").compile(dialect=dialect()))
    assert "is_published" in sql
    assert "deleted_at" in sql
    assert "restaurant_id" in sql
    assert "gallery_image_translations" in sql


@pytest.mark.asyncio
async def test_gallery_and_social_routes_are_in_openapi(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    paths = response.json()["paths"]
    assert "/api/v1/restaurants/{restaurant_id}/gallery" in paths
    assert "/api/v1/restaurants/{restaurant_id}/gallery/{image_id}" in paths
    assert "/api/v1/restaurants/{restaurant_id}/social-links" in paths
