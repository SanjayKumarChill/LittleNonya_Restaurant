from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.services.menu import _current_price_query, _menu_items_query


RESTAURANT_ID = uuid4()
OTHER_RESTAURANT_ID = uuid4()
CATEGORY_ID = uuid4()
ITEM_ID = uuid4()

CATEGORY = {
    "id": CATEGORY_ID,
    "category_code": "noodles",
    "sort_order": 1,
    "language_code": "zh-Hans",
    "name": "面食",
    "description": "Noodles",
}
ITEM = {
    "id": ITEM_ID,
    "item_code": "laksa",
    "category_id": CATEGORY_ID,
    "category_code": "noodles",
    "category_language_code": "en",
    "category_name": "Noodles",
    "language_code": "en",
    "name": "Laksa",
    "description": "Coconut noodle soup",
    "image_url": None,
    "availability_status": "active",
    "is_available": True,
    "availability_reason": None,
    "price": Decimal("12.50"),
    "currency_code": "SGD",
    "price_effective_from": date(2025, 1, 1),
    "price_effective_until": None,
}


async def _public_restaurant() -> None:
    return None


@pytest.mark.asyncio
async def test_category_listing_and_translation_selection(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.list_public_categories", new=AsyncMock(return_value=[CATEGORY])
    ) as list_categories:
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/categories?language=zh-Hans"
        )
    assert response.status_code == 200
    assert response.json()[0]["name"] == "面食"
    assert list_categories.await_args.kwargs["language"] == "zh-Hans"


@pytest.mark.asyncio
async def test_category_detail_not_found(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.get_public_category", new=AsyncMock(return_value=None)
    ):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/categories/{CATEGORY_ID}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Menu category not found"}


@pytest.mark.asyncio
async def test_menu_item_listing_and_category_filter(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.list_public_items", new=AsyncMock(return_value=[ITEM])
    ) as list_items:
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items"
            f"?category_id={CATEGORY_ID}&language=en&limit=10&offset=0"
        )
    assert response.status_code == 200
    assert response.json()[0]["price"] == "12.50"
    assert response.json()[0]["currency_code"] == "SGD"
    assert list_items.await_args.kwargs["category_id"] == CATEGORY_ID


@pytest.mark.asyncio
async def test_menu_item_detail_and_missing_item(client: AsyncClient, api_prefix: str) -> None:
    service = AsyncMock(side_effect=[ITEM, None])
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.get_public_item", new=service
    ):
        found = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items/{ITEM_ID}")
        missing = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items/{uuid4()}")
    assert found.status_code == 200
    assert found.json()["name"] == "Laksa"
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Menu item not found"}


@pytest.mark.asyncio
async def test_menu_requests_require_public_restaurant(client: AsyncClient, api_prefix: str) -> None:
    from fastapi import HTTPException

    with patch(
        "app.routes.menu._require_public_restaurant",
        new=AsyncMock(side_effect=HTTPException(status_code=404, detail="Restaurant not found")),
    ), patch("app.routes.menu.list_public_items", new=AsyncMock()) as list_items:
        response = await client.get(f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/menu/items")
    assert response.status_code == 404
    list_items.assert_not_awaited()


@pytest.mark.asyncio
async def test_branch_specific_prices_are_not_shared(client: AsyncClient, api_prefix: str) -> None:
    other_item = {**ITEM, "price": Decimal("9.00"), "currency_code": "CNY"}
    service = AsyncMock(side_effect=[[ITEM], [other_item]])
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.list_public_items", new=service
    ):
        singapore = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items")
        china = await client.get(f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/menu/items")
    assert singapore.json()[0]["price"] == "12.50"
    assert china.json()[0]["price"] == "9.00"
    assert service.await_args_list[0].args[1] == RESTAURANT_ID
    assert service.await_args_list[1].args[1] == OTHER_RESTAURANT_ID


@pytest.mark.asyncio
async def test_missing_translation_is_serialized_without_failure(client: AsyncClient, api_prefix: str) -> None:
    untranslated = {**ITEM, "language_code": None, "name": None, "description": None}
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.get_public_item", new=AsyncMock(return_value=untranslated)
    ):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items/{ITEM_ID}?language=zh-Hans")
    assert response.status_code == 200
    assert response.json()["name"] is None


@pytest.mark.asyncio
async def test_empty_menu_results_are_successful(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.list_public_items", new=AsyncMock(return_value=[])
    ):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_menu_database_error_returns_503(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.menu._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.menu.list_public_items",
        new=AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    ):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/menu/items")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database temporarily unavailable"}


def test_menu_queries_enforce_current_branch_price_and_availability() -> None:
    from sqlalchemy.dialects.postgresql import dialect

    price_sql = str(_current_price_query(RESTAURANT_ID).select().compile(dialect=dialect()))
    item_sql = str(_menu_items_query(RESTAURANT_ID, language="en").compile(dialect=dialect()))
    assert price_sql.count("CURRENT_DATE") >= 2
    assert "current_menu_prices" in item_sql
    assert "current_menu_availability" in item_sql
    assert "currency_code" in item_sql
