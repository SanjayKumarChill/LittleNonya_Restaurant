from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from app.services.special import _collection_query, _current_price_query, _special_items_query


RESTAURANT_ID = uuid4()
OTHER_RESTAURANT_ID = uuid4()
COLLECTION_ID = uuid4()
OTHER_COLLECTION_ID = uuid4()
ITEM_ID = uuid4()

COLLECTION = {
    "id": COLLECTION_ID,
    "collection_code": "summer-specials",
    "start_date": date(2025, 1, 1),
    "end_date": None,
    "sort_order": 1,
    "language_code": "zh-Hans",
    "title": "夏日特选",
    "description": "Summer specials",
}
ITEM = {
    "id": ITEM_ID,
    "collection_id": COLLECTION_ID,
    "item_code": "ube-cake",
    "language_code": "en",
    "name": "Ube Cake",
    "description": "Purple yam cake",
    "image_url": None,
    "availability_status": "available",
    "is_available": True,
    "availability_reason": None,
    "price": Decimal("8.50"),
    "currency_code": "SGD",
    "price_effective_from": date(2025, 1, 1),
    "price_effective_until": None,
}


@pytest.mark.asyncio
async def test_collection_listing_uses_requested_language(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.list_public_collections", new=AsyncMock(return_value=[COLLECTION])
    ) as list_collections:
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections?language=zh-Hans"
        )
    assert response.status_code == 200
    assert response.json()[0]["title"] == "夏日特选"
    assert list_collections.await_args.kwargs["language"] == "zh-Hans"


@pytest.mark.asyncio
async def test_collection_detail_and_missing_collection(client: AsyncClient, api_prefix: str) -> None:
    service = AsyncMock(side_effect=[COLLECTION, None])
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.get_public_collection", new=service
    ):
        found = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{COLLECTION_ID}"
        )
        missing = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{OTHER_COLLECTION_ID}"
        )
    assert found.status_code == 200
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Special collection not found"}


@pytest.mark.asyncio
async def test_collection_effective_dates_are_applied_in_query() -> None:
    from sqlalchemy.dialects.postgresql import dialect

    sql = str(_collection_query(RESTAURANT_ID, language="en").compile(dialect=dialect()))
    assert sql.count("CURRENT_DATE") >= 2
    assert "start_date" in sql
    assert "end_date" in sql


@pytest.mark.asyncio
async def test_special_item_listing_preserves_collection_scope(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.list_public_items", new=AsyncMock(return_value=[ITEM])
    ) as list_items:
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{COLLECTION_ID}/items"
        )
    assert response.status_code == 200
    assert response.json()[0]["collection_id"] == str(COLLECTION_ID)
    assert response.json()[0]["price"] == "8.50"
    assert list_items.await_args.args[2] == COLLECTION_ID


@pytest.mark.asyncio
async def test_special_item_detail_validates_collection_membership(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.get_public_item", new=AsyncMock(return_value=None)
    ) as get_item:
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{OTHER_COLLECTION_ID}/items/{ITEM_ID}"
        )
    assert response.status_code == 404
    assert response.json() == {"detail": "Special item not found"}
    assert get_item.await_args.args[2] == OTHER_COLLECTION_ID


@pytest.mark.asyncio
async def test_special_item_branch_prices_are_isolated(client: AsyncClient, api_prefix: str) -> None:
    other_item = {**ITEM, "price": Decimal("6.00"), "currency_code": "CNY"}
    service = AsyncMock(side_effect=[[ITEM], [other_item]])
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.list_public_items", new=service
    ):
        singapore = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{COLLECTION_ID}/items"
        )
        china = await client.get(
            f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/special-collections/{COLLECTION_ID}/items"
        )
    assert singapore.json()[0]["price"] == "8.50"
    assert china.json()[0]["price"] == "6.00"
    assert service.await_args_list[0].args[1] == RESTAURANT_ID
    assert service.await_args_list[1].args[1] == OTHER_RESTAURANT_ID


@pytest.mark.asyncio
async def test_special_item_availability_is_returned(client: AsyncClient, api_prefix: str) -> None:
    unavailable = {**ITEM, "is_available": False, "availability_reason": "seasonal"}
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.get_public_item", new=AsyncMock(return_value=unavailable)
    ):
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{COLLECTION_ID}/items/{ITEM_ID}"
        )
    assert response.status_code == 200
    assert response.json()["is_available"] is False
    assert response.json()["availability_reason"] == "seasonal"


@pytest.mark.asyncio
async def test_missing_special_translation_is_safe(client: AsyncClient, api_prefix: str) -> None:
    untranslated = {**ITEM, "language_code": None, "name": None, "description": None}
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.get_public_item", new=AsyncMock(return_value=untranslated)
    ):
        response = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{COLLECTION_ID}/items/{ITEM_ID}?language=zh-Hans"
        )
    assert response.status_code == 200
    assert response.json()["name"] is None


@pytest.mark.asyncio
async def test_special_empty_results_and_database_error(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.list_public_collections", new=AsyncMock(return_value=[])
    ):
        empty = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections")
    assert empty.status_code == 200
    assert empty.json() == []

    with patch("app.routes.special._require_public_restaurant", new=AsyncMock()), patch(
        "app.routes.special.list_public_items",
        new=AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    ):
        failed = await client.get(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/special-collections/{COLLECTION_ID}/items"
        )
    assert failed.status_code == 503
    assert failed.json() == {"detail": "Database temporarily unavailable"}


@pytest.mark.asyncio
async def test_special_routes_require_public_restaurant(client: AsyncClient, api_prefix: str) -> None:
    from fastapi import HTTPException

    with patch(
        "app.routes.special._require_public_restaurant",
        new=AsyncMock(side_effect=HTTPException(status_code=404, detail="Restaurant not found")),
    ), patch("app.routes.special.list_public_collections", new=AsyncMock()) as list_collections:
        response = await client.get(f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/special-collections")
    assert response.status_code == 404
    list_collections.assert_not_awaited()


def test_special_price_query_is_effective_dated_and_branch_scoped() -> None:
    from sqlalchemy.dialects.postgresql import dialect

    sql = str(_current_price_query(RESTAURANT_ID).select().compile(dialect=dialect()))
    assert sql.count("CURRENT_DATE") >= 2
    assert "restaurant_id" in sql


@pytest.mark.asyncio
async def test_special_item_query_compiles_with_price_and_availability_overlays() -> None:
    from sqlalchemy.dialects.postgresql import dialect

    sql = str(_special_items_query(RESTAURANT_ID, COLLECTION_ID, language="en").compile(dialect=dialect()))
    assert "current_special_item_prices" in sql
    assert "current_special_item_availability" in sql
    assert "special_collections" in sql
    assert "currency_code" in sql
