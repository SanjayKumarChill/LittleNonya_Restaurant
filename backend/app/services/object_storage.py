from __future__ import annotations

import asyncio
from pathlib import Path

from app.core.config import settings

_DEFAULT_UPLOADS_DIR = Path(__file__).resolve().parents[2] / "data" / "uploads"


def uploads_root() -> Path:
    configured = (settings.uploads_dir or "").strip()
    return Path(configured) if configured else _DEFAULT_UPLOADS_DIR


def oss_configured() -> bool:
    return bool(
        (settings.oss_endpoint or "").strip()
        and (settings.oss_bucket or "").strip()
        and (settings.oss_access_key_id or "").strip()
        and (settings.oss_access_key_secret or "").strip()
    )


def object_key(filename: str) -> str:
    prefix = (settings.oss_prefix or "").strip().strip("/")
    return f"{prefix}/{filename}" if prefix else filename


def public_upload_url(filename: str) -> str:
    public_base = (settings.oss_public_base_url or settings.uploads_public_base_url or "").strip().rstrip("/")
    if public_base:
        return f"{public_base}/{filename}"
    return f"/api/v1/uploads/{filename}"


def _s3_client():
    import boto3
    from botocore.config import Config

    endpoint = settings.oss_endpoint.strip()
    if not endpoint.startswith("http"):
        endpoint = "https://" + endpoint
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=settings.oss_access_key_id.strip(),
        aws_secret_access_key=settings.oss_access_key_secret.strip(),
        region_name=(settings.oss_region or "oss-cn-hongkong").strip(),
        config=Config(s3={"addressing_style": "virtual"}, signature_version="s3v4"),
    )


async def store_bytes(filename: str, data: bytes, content_type: str) -> None:
    if oss_configured():
        def _put() -> None:
            _s3_client().put_object(
                Bucket=settings.oss_bucket.strip(),
                Key=object_key(filename),
                Body=data,
                ContentType=content_type,
            )

        await asyncio.to_thread(_put)
        return
    root = uploads_root()
    root.mkdir(parents=True, exist_ok=True)
    target = (root / filename).resolve()
    if target.parent != root.resolve():
        raise ValueError("Invalid upload path")
    target.write_bytes(data)


async def load_bytes(filename: str) -> bytes | None:
    if oss_configured():
        def _get() -> bytes | None:
            try:
                response = _s3_client().get_object(Bucket=settings.oss_bucket.strip(), Key=object_key(filename))
            except Exception:
                return None
            body = response.get("Body")
            return body.read() if body is not None else None

        return await asyncio.to_thread(_get)
    root = uploads_root().resolve()
    target = (root / filename).resolve()
    if target.parent != root or not target.is_file():
        return None
    return target.read_bytes()
