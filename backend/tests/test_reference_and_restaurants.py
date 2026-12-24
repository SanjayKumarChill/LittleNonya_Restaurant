from datetime import date, time
from types import SimpleNamespace
from uuid import UUID, uuid4
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError


LANGUAGE = SimpleNamespace(language_code="en", display_name="English")
CURRENCY = SimpleNamespace(currency_code="SGD", currency_name="Singapore Dollar", minor_unit_digits=2)
RESTAURANT_ID = uuid4()
RESTAURANT = SimpleNamespace(
    id=RESTAURANT_ID,
    branch_name="Little Nonya Singapore",
    branch_code="singapore",
    country_code="SG",
    city="Singapore",
    address=None,
    phone=None,
    whatsapp=None,
    email=None,
    currency_code="SGD",
    timezone_name="Asia/Singapore",
    google_maps_url=None,
)
OPENING_HOURS = SimpleNamespace(
    id=uuid4(),
    restaurant_id=RESTAURANT_ID,
    day_of_week=1,
    opens_at=time(11, 0),
    closes_at=time(22, 0),
    closes_next_day=False,
    is_closed=False,
    valid_from=date(2025, 1, 1),
    valid_until=None,
)


@pytest.mark.asyncio
async def test_languages_listing(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.reference.list_active_languages", new=AsyncMock(return_value=[LANGUAGE])):
        response = await client.get(f"{api_prefix}/languages")
    assert response.status_code == 200
    assert response.json() == [{"language_code": "en", "display_name": "English"}]


@pytest.mark.asyncio
async def test_currencies_listing(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.reference.list_active_currencies", new=AsyncMock(return_value=[CURRENCY])):
        response = await client.get(f"{api_prefix}/currencies")
    assert response.status_code == 200
    assert response.json() == [
        {"currency_code": "SGD", "currency_name": "Singapore Dollar", "minor_unit_digits": 2}
    ]


@pytest.mark.asyncio
async def test_reference_empty_results_are_successful(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.reference.list_active_languages", new=AsyncMock(return_value=[])), patch(
        "app.routes.reference.list_active_currencies", new=AsyncMock(return_value=[])
    ):
        languages = await client.get(f"{api_prefix}/languages")
        currencies = await client.get(f"{api_prefix}/currencies")
    assert languages.status_code == currencies.status_code == 200
    assert languages.json() == currencies.json() == []


@pytest.mark.asyncio
async def test_restaurant_listing(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.restaurants.list_public_restaurants", new=AsyncMock(return_value=[RESTAURANT])):
        response = await client.get(f"{api_prefix}/restaurants?limit=10&offset=0")
    assert response.status_code == 200
    assert response.json()[0]["id"] == str(RESTAURANT_ID)
    assert response.json()[0]["timezone_name"] == "Asia/Singapore"


@pytest.mark.asyncio
async def test_restaurant_detail(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.restaurants.get_public_restaurant", new=AsyncMock(return_value=RESTAURANT)):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}")
    assert response.status_code == 200
    assert response.json()["branch_code"] == "singapore"


@pytest.mark.asyncio
async def test_restaurant_not_found(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.restaurants.get_public_restaurant", new=AsyncMock(return_value=None)):
        response = await client.get(f"{api_prefix}/restaurants/{uuid4()}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Restaurant not found"}


@pytest.mark.asyncio
async def test_opening_hours_are_scoped_to_public_restaurant(client: AsyncClient, api_prefix: str) -> None:
    with patch(
        "app.routes.restaurants.get_public_restaurant",
        new=AsyncMock(return_value=RESTAURANT),
    ), patch(
        "app.routes.restaurants.list_public_opening_hours",
        new=AsyncMock(return_value=[OPENING_HOURS]),
    ):
        response = await client.get(f"{api_prefix}/restaurants/{RESTAURANT_ID}/opening-hours")
    assert response.status_code == 200
    assert response.json()[0]["restaurant_id"] == str(RESTAURANT_ID)
    assert response.json()[0]["timezone_name"] == "Asia/Singapore"
    assert response.json()[0]["opens_at"] == "11:00:00"


@pytest.mark.asyncio
async def test_opening_hours_do_not_leak_for_another_branch(client: AsyncClient, api_prefix: str) -> None:
    hours_query = AsyncMock(return_value=[OPENING_HOURS])
    with patch("app.routes.restaurants.get_public_restaurant", new=AsyncMock(return_value=None)), patch(
        "app.routes.restaurants.list_public_opening_hours", new=hours_query
    ):
        response = await client.get(f"{api_prefix}/restaurants/{uuid4()}/opening-hours")
    assert response.status_code == 404
    hours_query.assert_not_awaited()


@pytest.mark.asyncio
async def test_reference_database_error_returns_503(client: AsyncClient, api_prefix: str) -> None:
    with patch(
        "app.routes.reference.list_active_languages",
        new=AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    ):
        response = await client.get(f"{api_prefix}/languages")
    assert response.status_code == 503
    assert response.json() == {"detail": "Reference data temporarily unavailable"}


@pytest.mark.asyncio
async def test_restaurant_database_error_returns_503(client: AsyncClient, api_prefix: str) -> None:
    with patch(
        "app.routes.restaurants.list_public_restaurants",
        new=AsyncMock(side_effect=SQLAlchemyError("database unavailable")),
    ):
        response = await client.get(f"{api_prefix}/restaurants")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database temporarily unavailable"}


@pytest.mark.asyncio
async def test_new_routes_are_in_openapi(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    paths = response.json()["paths"]
    assert "/api/v1/languages" in paths
    assert "/api/v1/currencies" in paths
    assert "/api/v1/restaurants" in paths
    assert "/api/v1/restaurants/{restaurant_id}" in paths
    assert "/api/v1/restaurants/{restaurant_id}/opening-hours" in paths
