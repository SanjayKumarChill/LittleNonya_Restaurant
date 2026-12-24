from datetime import date, time
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError


RESTAURANT_ID = uuid4()
OTHER_RESTAURANT_ID = uuid4()
PUBLIC_RESTAURANT = SimpleNamespace(id=RESTAURANT_ID, country_code="SG")
ENQUIRY_ID = uuid4()
FEEDBACK_ID = uuid4()

ENQUIRY_PAYLOAD = {
    "customer_name": "A Customer",
    "email": "customer@example.com",
    "phone": "+65 5555 5555",
    "preferred_date": "2026-12-20",
    "preferred_time": "19:30:00",
    "party_size": 4,
    "customer_message": "Please let us know about the available dining options.",
    "preferred_contact_method": "email",
    "language_code": "en",
}
FEEDBACK_PAYLOAD = {
    "customer_name": "A Customer",
    "rating": 5,
    "feedback_message": "The food and service were excellent.",
    "visit_date": "2026-12-10",
    "language_code": "en",
}


@pytest.mark.asyncio
async def test_successful_enquiry_submission_and_branch_association(
    client: AsyncClient, api_prefix: str
) -> None:
    created = SimpleNamespace(id=ENQUIRY_ID)
    with patch("app.routes.enquiry.get_public_restaurant", new=AsyncMock(return_value=PUBLIC_RESTAURANT)), patch(
        "app.routes.enquiry.create_public_enquiry", new=AsyncMock(return_value=created)
    ) as create_enquiry:
        response = await client.post(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/enquiries",
            json=ENQUIRY_PAYLOAD,
        )
    assert response.status_code == 201
    assert response.json()["id"] == str(ENQUIRY_ID)
    assert response.json()["status"] == "pending"
    assert "confirmed reservation" in response.json()["message"]
    assert create_enquiry.await_args.args[1].id == RESTAURANT_ID
    assert create_enquiry.await_args.args[2].customer_message == ENQUIRY_PAYLOAD["customer_message"]


@pytest.mark.asyncio
async def test_successful_feedback_submission_is_hidden_until_moderated(
    client: AsyncClient, api_prefix: str
) -> None:
    created = SimpleNamespace(id=FEEDBACK_ID)
    with patch("app.routes.feedback.get_public_restaurant", new=AsyncMock(return_value=PUBLIC_RESTAURANT)), patch(
        "app.routes.feedback.create_public_feedback", new=AsyncMock(return_value=created)
    ) as create_feedback:
        response = await client.post(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/feedback",
            json=FEEDBACK_PAYLOAD,
        )
    assert response.status_code == 201
    assert response.json() == {
        "id": str(FEEDBACK_ID),
        "message": "Feedback received for moderation.",
    }
    assert create_feedback.await_args.args[1].id == RESTAURANT_ID
    assert create_feedback.await_args.args[2].rating == 5


@pytest.mark.asyncio
async def test_unknown_restaurant_returns_404_without_create(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.enquiry.get_public_restaurant", new=AsyncMock(return_value=None)), patch(
        "app.routes.enquiry.create_public_enquiry", new=AsyncMock()
    ) as create_enquiry:
        response = await client.post(
            f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/enquiries",
            json=ENQUIRY_PAYLOAD,
        )
    assert response.status_code == 404
    create_enquiry.assert_not_awaited()


@pytest.mark.asyncio
async def test_feedback_unknown_restaurant_returns_404(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.routes.feedback.get_public_restaurant", new=AsyncMock(return_value=None)):
        response = await client.post(
            f"{api_prefix}/restaurants/{OTHER_RESTAURANT_ID}/feedback",
            json=FEEDBACK_PAYLOAD,
        )
    assert response.status_code == 404
    assert response.json() == {"detail": "Restaurant not found"}


@pytest.mark.asyncio
async def test_enquiry_validation_rejects_missing_invalid_and_unsupported_fields(
    client: AsyncClient, api_prefix: str
) -> None:
    missing = {key: value for key, value in ENQUIRY_PAYLOAD.items() if key != "customer_message"}
    invalid = {**ENQUIRY_PAYLOAD, "email": "not-an-email", "party_size": 21}
    unsupported = {**ENQUIRY_PAYLOAD, "restaurant_id": str(OTHER_RESTAURANT_ID)}
    for payload in (missing, invalid, unsupported):
        response = await client.post(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/enquiries",
            json=payload,
        )
        assert response.status_code == 422
        assert "customer@example.com" not in response.text
        assert ENQUIRY_PAYLOAD["customer_message"] not in response.text


@pytest.mark.asyncio
async def test_enquiry_validation_rejects_unpaired_datetime_and_overlong_values(
    client: AsyncClient, api_prefix: str
) -> None:
    unpaired = {**ENQUIRY_PAYLOAD, "preferred_time": None}
    overlong = {**ENQUIRY_PAYLOAD, "customer_name": "x" * 121}
    for payload in (unpaired, overlong):
        response = await client.post(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/enquiries",
            json=payload,
        )
        assert response.status_code == 422


@pytest.mark.asyncio
async def test_feedback_validation_rejects_invalid_rating_message_and_extra_field(
    client: AsyncClient, api_prefix: str
) -> None:
    invalid_rating = {**FEEDBACK_PAYLOAD, "rating": 6}
    short_message = {**FEEDBACK_PAYLOAD, "feedback_message": "short"}
    extra_field = {**FEEDBACK_PAYLOAD, "admin_response": "not allowed"}
    for payload in (invalid_rating, short_message, extra_field):
        response = await client.post(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/feedback",
            json=payload,
        )
        assert response.status_code == 422
        assert "not allowed" not in response.text


@pytest.mark.asyncio
async def test_database_failure_returns_safe_503_without_personal_data(
    client: AsyncClient, api_prefix: str
) -> None:
    with patch("app.routes.enquiry.get_public_restaurant", new=AsyncMock(return_value=PUBLIC_RESTAURANT)), patch(
        "app.routes.enquiry.create_public_enquiry",
        new=AsyncMock(side_effect=SQLAlchemyError("sensitive database details")),
    ):
        response = await client.post(
            f"{api_prefix}/restaurants/{RESTAURANT_ID}/enquiries",
            json=ENQUIRY_PAYLOAD,
        )
    assert response.status_code == 503
    assert response.json() == {"detail": "Database temporarily unavailable"}
    assert "sensitive" not in response.text
    assert ENQUIRY_PAYLOAD["customer_message"] not in response.text


@pytest.mark.asyncio
async def test_openapi_documents_submission_endpoints(client: AsyncClient) -> None:
    response = await client.get("/openapi.json")
    paths = response.json()["paths"]
    assert "/api/v1/restaurants/{restaurant_id}/enquiries" in paths
    assert paths["/api/v1/restaurants/{restaurant_id}/enquiries"]["post"]["responses"]["201"]
    assert "/api/v1/restaurants/{restaurant_id}/feedback" in paths
    assert paths["/api/v1/restaurants/{restaurant_id}/feedback"]["post"]["responses"]["201"]
