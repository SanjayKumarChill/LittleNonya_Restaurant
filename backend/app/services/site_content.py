from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.site import SiteOverride

KEY_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$")
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "site-overrides.json"


def overrides_file() -> Path:
    configured = settings.site_overrides_path.strip()
    return Path(configured) if configured else DEFAULT_PATH


def _serialize(row: SiteOverride) -> dict[str, str]:
    updated = row.updated_at.isoformat() if row.updated_at else datetime.now(timezone.utc).isoformat()
    entry = {"text": row.text, "updated_at": updated}
    if row.zh:
        entry["zh"] = row.zh
    return entry


async def read_overrides(session: AsyncSession) -> dict[str, dict[str, str]]:
    rows = (await session.execute(select(SiteOverride))).scalars().all()
    return {row.key: _serialize(row) for row in rows}


async def save_override(session: AsyncSession, key: str, text: str, zh: str | None) -> dict[str, str]:
    if not KEY_PATTERN.match(key):
        raise ValueError("Invalid content key")
    now = datetime.now(timezone.utc)
    row = await session.get(SiteOverride, key)
    if row is None:
        row = SiteOverride(key=key, text=text, zh=zh, updated_at=now)
        session.add(row)
    else:
        row.text = text
        row.zh = zh
        row.updated_at = now
    await session.commit()
    await session.refresh(row)
    return _serialize(row)


async def delete_override(session: AsyncSession, key: str) -> bool:
    if not KEY_PATTERN.match(key):
        raise ValueError("Invalid content key")
    result = await session.execute(delete(SiteOverride).where(SiteOverride.key == key))
    await session.commit()
    return bool(result.rowcount)


def load_overrides_file(path: Path | None = None) -> dict[str, dict[str, str]]:
    target = path or overrides_file()
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    cleaned: dict[str, dict[str, str]] = {}
    for key, value in data.items():
        if isinstance(key, str) and isinstance(value, dict) and KEY_PATTERN.match(key):
            text = value.get("text")
            if isinstance(text, str) and text:
                entry = {"text": text.replace("ShanghaI", "Shanghai")}
                zh = value.get("zh")
                if isinstance(zh, str) and zh:
                    entry["zh"] = zh.replace("ShanghaI", "Shanghai")
                cleaned[key] = entry
    return cleaned


async def import_overrides_from_file(session: AsyncSession, path: Path | None = None, *, overwrite: bool = False) -> int:
    payload = load_overrides_file(path)
    imported = 0
    now = datetime.now(timezone.utc)
    for key, entry in payload.items():
        existing = await session.get(SiteOverride, key)
        if existing is not None and not overwrite:
            continue
        if existing is None:
            session.add(SiteOverride(key=key, text=entry["text"], zh=entry.get("zh"), updated_at=now))
        else:
            existing.text = entry["text"]
            existing.zh = entry.get("zh")
            existing.updated_at = now
        imported += 1
    if imported:
        await session.commit()
    return imported
