from __future__ import annotations

from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.site import SiteSetting

SETTING_KEYS = (
    "dianping_url",
    "map_query_zh",
    "map_amap_url",
    "map_baidu_url",
    "address_zh",
)

DEFAULT_ADDRESS_EN = "B1-12, Twin Lions Plaza, 399 Dong Changzhi Road, Hongkou District, Shanghai, China"
DEFAULT_ADDRESS_ZH = "上海市虹口区东长治路399号双狮汇B1—12娘惹文化馆"
DEFAULT_MAP_QUERY_ZH = "上海市虹口区东长治路399号双狮汇"


def default_settings() -> dict[str, str]:
    query_zh = (settings.map_query_zh or DEFAULT_MAP_QUERY_ZH).strip() or DEFAULT_MAP_QUERY_ZH
    address_zh = (settings.address_zh or DEFAULT_ADDRESS_ZH).strip() or DEFAULT_ADDRESS_ZH
    amap = (settings.map_amap_url or "").strip()
    baidu = (settings.map_baidu_url or "").strip()
    if not amap:
        amap = "https://uri.amap.com/search?keyword=" + quote(query_zh) + "&city=" + quote("上海")
    if not baidu:
        baidu = "https://map.baidu.com/search?querytype=s&wd=" + quote(query_zh)
    return {
        "dianping_url": (settings.dianping_url or "").strip(),
        "map_query_zh": query_zh,
        "map_amap_url": amap,
        "map_baidu_url": baidu,
        "address_zh": address_zh,
        "address_en": DEFAULT_ADDRESS_EN,
    }


async def read_settings(session: AsyncSession) -> dict[str, str]:
    values = default_settings()
    rows = (await session.execute(select(SiteSetting))).scalars().all()
    stored = {row.key: row.value for row in rows}
    for key in SETTING_KEYS:
        if key in stored:
            values[key] = stored[key]
    query_zh = values.get("map_query_zh") or DEFAULT_MAP_QUERY_ZH
    if not stored.get("map_amap_url"):
        values["map_amap_url"] = "https://uri.amap.com/search?keyword=" + quote(query_zh) + "&city=" + quote("上海")
    if not stored.get("map_baidu_url"):
        values["map_baidu_url"] = "https://map.baidu.com/search?querytype=s&wd=" + quote(query_zh)
    return values


async def save_settings(session: AsyncSession, updates: dict[str, str]) -> dict[str, str]:
    for key, value in updates.items():
        if key not in SETTING_KEYS:
            raise ValueError("Unknown setting")
        row = await session.get(SiteSetting, key)
        cleaned = (value or "").strip()
        if row is None:
            session.add(SiteSetting(key=key, value=cleaned))
        else:
            row.value = cleaned
    await session.commit()
    return await read_settings(session)
