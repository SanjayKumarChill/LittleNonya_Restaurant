from datetime import date, datetime, time, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.security import generate_csrf_token
from app.schemas.admin_content import (
    CategoryResponse,
    ItemResponse,
    validate_media_url,
)
from app.schemas.admin_management import OpeningHoursItemInput
from app.services.admin_auth import AdminPrincipal
from app.services.admin_bootstrap import PERMISSIONS

ORIGIN = "http://localhost:5500"
ADMIN_ID = uuid4()
SESSION_ID = uuid4()
CN_BRANCH = uuid4()
SG_BRANCH = uuid4()
PRINCIPAL = AdminPrincipal(
    id=ADMIN_ID,
    email="admin@example.com",
    username="admin",
    role_code="owner",
    session_id=SESSION_ID,
)


def test_validate_media_url_accepts_https_uploads_and_local_images() -> None:
    assert validate_media_url("https://cdn.example.com/photo.jpg") == "https://cdn.example.com/photo.jpg"
    upload_path = f"/api/v1/uploads/{uuid4()}.png"
    assert validate_media_url(upload_path) == upload_path
    assert validate_media_url("images/menu/crab.jpg") == "images/menu/crab.jpg"
    assert validate_media_url(None) is None
    with pytest.raises(ValueError):
        validate_media_url("javascript:alert(1)")
    with pytest.raises(ValueError):
        validate_media_url("data:image/png;base64,abc")
    with pytest.raises(ValueError):
        validate_media_url("/api/v1/uploads/../../etc/passwd")


def test_content_schemas_support_datetime_deleted_at_and_translations() -> None:
    now = datetime.now(timezone.utc)
    cat = CategoryResponse(
        id=uuid4(),
        category_code="mains",
        sort_order=1,
        is_active=False,
        deleted_at=now,
        translations=[{"language_code": "en", "name": "Mains", "description": "Hot dishes"}],
    )
    assert isinstance(cat.deleted_at, datetime)
    assert cat.translations[0].name == "Mains"

    item = ItemResponse(
        id=uuid4(),
        item_code="nyonya-laksa",
        category_id=cat.id,
        image_url=f"/api/v1/uploads/{uuid4()}.webp",
        availability_status="discontinued",
        sort_order=2,
        deleted_at=now,
        translations=[{"language_code": "zh-Hans", "name": "娘惹叻沙", "description": None}],
    )
    assert item.translations[0].language_code == "zh-Hans"


def test_opening_hours_validation_rules() -> None:
    ok = OpeningHoursItemInput(
        day_of_week=1,
        opens_at=time(11, 0),
        closes_at=time(21, 30),
        valid_from=date(2026, 1, 1),
    )
    assert ok.is_closed is False

    closed = OpeningHoursItemInput(
        day_of_week=2,
        is_closed=True,
        valid_from=date(2026, 1, 1),
    )
    assert closed.opens_at is None

    with pytest.raises(ValueError):
        OpeningHoursItemInput(
            day_of_week=3,
            opens_at=time(22, 0),
            closes_at=time(10, 0),
            closes_next_day=False,
            valid_from=date(2026, 1, 1),
        )
    with pytest.raises(ValueError):
        OpeningHoursItemInput(
            day_of_week=4,
            is_closed=True,
            opens_at=time(10, 0),
            closes_at=time(12, 0),
            valid_from=date(2026, 1, 1),
        )


def test_bootstrap_defines_all_cms_permissions() -> None:
    codes = {code for code, _ in PERMISSIONS}
    assert {
        "dashboard.read",
        "restaurant.manage",
        "admin.user.manage",
        "admin.rbac.manage",
        "menu.manage",
        "special.manage",
        "gallery.manage",
        "inbox.manage",
        "site.content.manage",
    }.issubset(codes)


@pytest.mark.asyncio
async def test_phase52_routes_are_registered(client: AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    expected = {
        "/api/v1/admin/gallery",
        "/api/v1/admin/gallery/{image_id}",
        "/api/v1/admin/uploads/image",
        "/api/v1/uploads/{filename}",
        "/api/v1/admin/restaurants/{restaurant_id}/opening-hours",
        "/api/v1/admin/restaurants/{restaurant_id}/social-links",
        "/api/v1/admin/social-links/{link_id}",
        "/api/v1/admin/menu/categories/{category_id}/restore",
        "/api/v1/admin/menu/items/{item_id}/restore",
        "/api/v1/admin/menu/items/{item_id}/prices",
        "/api/v1/admin/menu/items/{item_id}/availability",
        "/api/v1/admin/special-collections/{collection_id}/restore",
        "/api/v1/admin/special-items/{item_id}/restore",
        "/api/v1/admin/special-items/{item_id}/prices",
        "/api/v1/admin/special-items/{item_id}/availability",
        "/api/v1/admin/inbox",
        "/api/v1/admin/site/overrides/{key}",
    }
    assert expected.issubset(paths)


@pytest.mark.asyncio
async def test_upload_image_rejects_non_image_and_accepts_valid_png(
    client: AsyncClient, api_prefix: str, tmp_path: Path
) -> None:
    raw_token = "session-raw-token"
    csrf_token = generate_csrf_token(raw_token)
    original_dir = settings.uploads_dir
    settings.uploads_dir = str(tmp_path)
    try:
        with patch("app.services.admin_rbac.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
            "app.services.admin_rbac.resolve_effective_permissions",
            new=AsyncMock(return_value={"gallery.manage"}),
        ):
            bad = await client.post(
                f"{api_prefix}/admin/uploads/image",
                files={"file": ("evil.png", b"not-a-real-image-bytes", "image/png")},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
                cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
            )
            assert bad.status_code == 400

            png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
            good = await client.post(
                f"{api_prefix}/admin/uploads/image",
                files={"file": ("dish.png", png_bytes, "image/png")},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf_token},
                cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
            )
            assert good.status_code == 201
            body = good.json()
            assert body["url"].startswith("/api/v1/uploads/")
            assert body["content_type"] == "image/png"

            served = await client.get(body["url"])
            assert served.status_code == 200
            assert served.headers.get("x-content-type-options") == "nosniff"
            assert served.content == png_bytes

            traversal = await client.get(f"{api_prefix}/uploads/..secret.png")
            assert traversal.status_code == 404
    finally:
        settings.uploads_dir = original_dir


@pytest.mark.asyncio
async def test_inbox_blocks_cross_branch_access(client: AsyncClient, api_prefix: str) -> None:
    with patch("app.services.admin_rbac.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)), patch(
        "app.services.admin_rbac.resolve_effective_permissions",
        new=AsyncMock(return_value={"inbox.manage"}),
    ), patch(
        "app.routes.admin_inbox.has_restaurant_scope",
        new=AsyncMock(return_value=False),
    ):
        response = await client.get(
            f"{api_prefix}/admin/inbox?restaurant_id={SG_BRANCH}",
            cookies={"little_nonya_admin_session": "tok"},
        )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_site_overrides_requires_csrf_and_permission(client: AsyncClient, api_prefix: str) -> None:
    raw_token = "tok"
    csrf_token = generate_csrf_token(raw_token)
    with patch("app.services.admin_rbac.get_current_admin", new=AsyncMock(return_value=PRINCIPAL)):
        missing_csrf = await client.put(
            f"{api_prefix}/admin/site/overrides/index:h1:1",
            json={"text": "Updated"},
            headers={"Origin": ORIGIN},
            cookies={"little_nonya_admin_session": raw_token, "little_nonya_admin_csrf": csrf_token},
        )
    assert missing_csrf.status_code == 403


def test_alembic_single_head_revision() -> None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["e7a1c4b8d2f0"]


@pytest.mark.asyncio
async def test_idle_session_expires_and_revokes_after_timeout() -> None:
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from app.core.security import session_token_hash
    from app.services.admin_auth import find_current_admin

    raw_token = "idle-test-token"
    stale_time = datetime.now(timezone.utc) - timedelta(seconds=1900)
    fake_session = SimpleNamespace(
        id=uuid4(),
        session_token_hash=session_token_hash(raw_token),
        last_activity_at=stale_time,
    )
    fake_user = SimpleNamespace(id=uuid4(), email="admin@local", username="admin")
    fake_role = SimpleNamespace(role_code="owner")

    first_res = MagicMock()
    first_res.first.return_value = (fake_session, fake_user, fake_role)
    db = AsyncMock()
    db.execute.side_effect = [first_res, MagicMock()]

    principal = await find_current_admin(db, raw_token)
    assert principal is None
    assert db.execute.await_count == 2
    assert db.commit.await_count == 1


@pytest.mark.asyncio
async def test_admin_security_headers_are_set(client: AsyncClient, api_prefix: str) -> None:
    resp = await client.get(f"{api_prefix}/admin/auth/me")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert "no-store" in (resp.headers.get("cache-control") or "")


@pytest.mark.asyncio
async def test_handle_write_rolls_back_and_classifies_integrity_errors() -> None:
    from sqlalchemy.exc import IntegrityError
    from fastapi import HTTPException
    from app.routes.admin_content import _handle_write

    class FakeOrig(Exception):
        def __init__(self, msg: str, sqlstate: str):
            super().__init__(msg)
            self.sqlstate = sqlstate

    session = MagicMock()
    session.rollback = AsyncMock()

    async def fail_dup(sess):
        raise IntegrityError("INSERT", {}, FakeOrig("ix_menu_categories_category_code_active_lower", "23505"))

    with pytest.raises(HTTPException) as exc_dup:
        await _handle_write(fail_dup, session)
    assert exc_dup.value.status_code == 409
    assert "category code already exists" in exc_dup.value.detail
    assert session.rollback.await_count == 1

    async def fail_lang(sess):
        raise IntegrityError("INSERT", {}, FakeOrig("fk_menu_category_translations_language_code_languages", "23503"))

    with pytest.raises(HTTPException) as exc_lang:
        await _handle_write(fail_lang, session)
    assert exc_lang.value.status_code == 400
    assert "Language code" in exc_lang.value.detail
    assert session.rollback.await_count == 2

    async def fail_check(sess):
        raise IntegrityError("INSERT", {}, FakeOrig("ck_menu_items_image_url_https", "23514"))

    with pytest.raises(HTTPException) as exc_img:
        await _handle_write(fail_check, session)
    assert exc_img.value.status_code == 400
    assert "a9f4c2d1e8b3" in exc_img.value.detail
    assert session.rollback.await_count == 3
