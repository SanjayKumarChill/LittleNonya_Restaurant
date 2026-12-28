from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.admin_auth import AdminLoginRequest
from app.services.email import NullEmailProvider, SmtpEmailProvider, get_email_provider
from app.services.object_storage import oss_configured, public_upload_url
from app.services.site_content import KEY_PATTERN, load_overrides_file
from app.services.site_settings import default_settings


def test_login_requires_a_real_email_and_rejects_admin_local_default() -> None:
    payload = AdminLoginRequest(email="Owner@Example.com", password="secret")
    assert payload.email == "owner@example.com"
    with pytest.raises(ValidationError):
        AdminLoginRequest(email="admin@local", password="secret")
    with pytest.raises(ValidationError):
        AdminLoginRequest(password="secret")


def test_idle_timeout_defaults_to_thirty_minutes() -> None:
    settings = Settings(
        DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@test.invalid:5432/testdb",
        _env_file=None,
    )
    assert settings.admin_session_idle_timeout_seconds == 1800


def test_smtp_provider_is_selected_when_configured() -> None:
    with patch("app.services.email.settings") as fake:
        fake.smtp_host = "smtpdm.aliyun.com"
        fake.smtp_from = "noreply@example.com"
        fake.smtp_username = ""
        assert isinstance(get_email_provider(), SmtpEmailProvider)
    with patch("app.services.email.settings") as fake:
        fake.smtp_host = ""
        fake.smtp_from = ""
        fake.smtp_username = ""
        assert isinstance(get_email_provider(), NullEmailProvider)


def test_override_import_corrects_shanghai_typo(tmp_path) -> None:
    path = tmp_path / "site-overrides.json"
    path.write_text('{"index:p:1": {"text": "Est. 2019 · ShanghaI"}}', encoding="utf-8")
    loaded = load_overrides_file(path)
    assert loaded["index:p:1"]["text"] == "Est. 2019 · Shanghai"
    assert KEY_PATTERN.match("specials:static:christmas")


def test_default_map_settings_use_existing_chinese_address() -> None:
    values = default_settings()
    assert values["address_zh"] == "上海市虹口区东长治路399号双狮汇B1—12娘惹文化馆"
    assert values["map_query_zh"] == "上海市虹口区东长治路399号双狮汇"
    assert "双狮汇" in values["map_amap_url"] or "%E5%8F%8C%E7%8B%AE%E6%B1%87" in values["map_amap_url"]
    assert values["map_amap_url"].startswith("https://uri.amap.com/")
    assert values["map_baidu_url"].startswith("https://map.baidu.com/")
    assert values["dianping_url"] == ""


def test_local_upload_url_stays_on_the_site_origin() -> None:
    with patch("app.services.object_storage.settings") as fake:
        fake.oss_public_base_url = ""
        fake.uploads_public_base_url = ""
        fake.oss_endpoint = ""
        fake.oss_bucket = ""
        fake.oss_access_key_id = ""
        fake.oss_access_key_secret = ""
        assert public_upload_url("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee.jpg") == (
            "/api/v1/uploads/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee.jpg"
        )
        assert oss_configured() is False


@pytest.mark.asyncio
async def test_public_overrides_and_settings_are_readable(client: AsyncClient, api_prefix: str) -> None:
    overrides = {"index:p:1": {"text": "Est. 2019 · Shanghai", "updated_at": datetime.now(timezone.utc).isoformat()}}
    settings_payload = default_settings()
    with patch("app.routes.site_content.read_overrides", new=AsyncMock(return_value=overrides)), patch(
        "app.routes.site_content.read_settings", new=AsyncMock(return_value=settings_payload)
    ):
        listed = await client.get(f"{api_prefix}/site/overrides")
        settings_resp = await client.get(f"{api_prefix}/site/settings")
    assert listed.status_code == 200
    assert listed.json()["index:p:1"]["text"] == "Est. 2019 · Shanghai"
    assert settings_resp.status_code == 200
    assert settings_resp.json()["dianping_url"] == ""


@pytest.mark.asyncio
async def test_translation_merge_keeps_the_other_language() -> None:
    from app.models.menu import MenuItemTranslation
    from app.services.admin_content import _merge_translations

    existing = SimpleNamespace(language_code="zh-Hans", name="旧名", description="旧描述")
    session = MagicMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = [existing]
    session.execute = AsyncMock(return_value=result)
    session.add = MagicMock()
    value = SimpleNamespace(language_code="en", name="New name", description="New description")
    await _merge_translations(session, MenuItemTranslation, "item_id", uuid4(), [value])
    assert existing.name == "旧名"
    session.add.assert_called_once()


@pytest.mark.asyncio
async def test_login_failure_message_stays_generic(client: AsyncClient, api_prefix: str) -> None:
    from app.services.admin_auth import AuthenticationFailure

    with patch("app.routes.admin_auth.authenticate_admin", new=AsyncMock(side_effect=AuthenticationFailure())):
        response = await client.post(
            f"{api_prefix}/admin/auth/login",
            json={"email": "owner@example.com", "password": "wrong-password"},
            headers={"Origin": "http://localhost:5500"},
        )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"
