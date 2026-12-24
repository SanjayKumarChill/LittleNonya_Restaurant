import json
import os
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings

KEY_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$")
_LOCK = threading.Lock()
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "site-overrides.json"


def overrides_file() -> Path:
    configured = settings.site_overrides_path.strip()
    return Path(configured) if configured else DEFAULT_PATH


def read_overrides() -> dict[str, dict[str, str]]:
    path = overrides_file()
    with _LOCK:
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    if not isinstance(data, dict):
        return {}
    return {key: value for key, value in data.items() if isinstance(key, str) and isinstance(value, dict)}


def save_override(key: str, text: str, zh: str | None) -> dict[str, str]:
    if not KEY_PATTERN.match(key):
        raise ValueError("Invalid content key")
    entry = {"text": text, "updated_at": datetime.now(timezone.utc).isoformat()}
    if zh is not None:
        entry["zh"] = zh
    with _LOCK:
        path = overrides_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {}
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
            except (OSError, ValueError):
                data = {}
        data[key] = entry
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    return entry


def delete_override(key: str) -> bool:
    if not KEY_PATTERN.match(key):
        raise ValueError("Invalid content key")
    with _LOCK:
        path = overrides_file()
        if not path.exists():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if not isinstance(data, dict) or key not in data:
            return False
        del data[key]
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
        return True
