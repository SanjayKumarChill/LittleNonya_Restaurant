import pytest
from httpx import AsyncClient

from app.schemas.admin_management import RestaurantCreateRequest


def test_restaurant_schema_requires_country_currency_timezone_alignment() -> None:
    with pytest.raises(ValueError):
        RestaurantCreateRequest(
            branch_name="Mainland",
            branch_code="mainland-cn",
            country_code="CN",
            currency_code="SGD",
            timezone_name="Asia/Singapore",
        )


@pytest.mark.asyncio
async def test_admin_management_routes_are_registered(client: AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    expected = {
        "/api/v1/admin/dashboard",
        "/api/v1/admin/restaurants",
        "/api/v1/admin/users",
        "/api/v1/admin/users/{admin_id}/scopes",
        "/api/v1/admin/roles",
        "/api/v1/admin/permissions",
        "/api/v1/admin/roles/{role_code}/permissions",
    }
    assert expected.issubset(paths)


@pytest.mark.asyncio
async def test_admin_content_management_routes_are_registered(client: AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    expected = {
        "/api/v1/admin/menu/categories",
        "/api/v1/admin/menu/items",
        "/api/v1/admin/menu/items/{item_id}/prices",
        "/api/v1/admin/menu/items/{item_id}/availability",
        "/api/v1/admin/special-collections",
        "/api/v1/admin/special-items",
        "/api/v1/admin/special-items/{item_id}/prices",
        "/api/v1/admin/special-items/{item_id}/availability",
    }
    assert expected.issubset(paths)


def test_price_and_availability_dates_are_validated() -> None:
    from datetime import date
    from uuid import uuid4

    from app.schemas.admin_content import AvailabilityInput, PriceInput

    with pytest.raises(ValueError):
        PriceInput(
            restaurant_id=uuid4(), price="10.00", effective_from=date(2026, 2, 1), effective_until=date(2026, 1, 1)
        )
    with pytest.raises(ValueError):
        AvailabilityInput(
            restaurant_id=uuid4(), is_available=True, effective_from=date(2026, 2, 1), effective_until=date(2026, 1, 1)
        )
