from __future__ import annotations

import re
from email.parser import BytesParser
from email.policy import default as email_default_policy
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from pydantic import BaseModel

from app.core.config import settings
from app.services.admin_auth import AdminPrincipal
from app.services.admin_rbac import require_any_write_permission
from app.services.object_storage import load_bytes, public_upload_url, store_bytes, uploads_root

admin_router = APIRouter(prefix="/admin/uploads", tags=["admin media uploads"])
public_router = APIRouter(prefix="/uploads", tags=["media uploads"])

_FILENAME_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(jpg|png|webp|gif)$")

_MEDIA_TYPES = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "gif": "image/gif",
}


class UploadImageResponse(BaseModel):
    url: str
    filename: str
    content_type: str
    size: int


def _sniff_image_ext(data: bytes) -> str | None:
    if len(data) < 12:
        return None
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    return None


def _extract_upload_bytes(content_type: str, body: bytes) -> bytes:
    lower_ct = (content_type or "").lower()
    if "multipart/form-data" in lower_ct:
        header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
        msg = BytesParser(policy=email_default_policy).parsebytes(header + body)
        for part in msg.iter_parts():
            disp = part.get_content_disposition()
            if disp == "form-data":
                name = part.get_param("name", header="content-disposition")
                if name == "file" or part.get_filename():
                    payload = part.get_payload(decode=True)
                    if payload is not None:
                        return payload
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing image file in form data")
    if lower_ct.startswith("image/"):
        return body
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Upload must use multipart/form-data or an image/* Content-Type",
    )


@admin_router.post("/image", response_model=UploadImageResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    request: Request,
    principal: AdminPrincipal = Depends(
        require_any_write_permission("menu.manage", "special.manage", "gallery.manage", "restaurant.manage")
    ),
) -> UploadImageResponse:
    max_bytes = settings.uploads_max_bytes
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > max_bytes + 64 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {max_bytes // (1024 * 1024)} MB",
        )

    raw_body = await request.body()
    if len(raw_body) > max_bytes + 64 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {max_bytes // (1024 * 1024)} MB",
        )

    data = _extract_upload_bytes(request.headers.get("content-type", ""), raw_body)
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum size of {max_bytes // (1024 * 1024)} MB",
        )

    ext = _sniff_image_ext(data)
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only valid JPEG, PNG, WebP, or GIF images are allowed",
        )

    filename = f"{uuid4()}.{ext}"
    try:
        await store_bytes(filename, data, _MEDIA_TYPES[ext])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid upload path") from exc
    return UploadImageResponse(
        url=public_upload_url(filename),
        filename=filename,
        content_type=_MEDIA_TYPES[ext],
        size=len(data),
    )


@public_router.get("/{filename}")
async def serve_upload(filename: str) -> Response:
    if not _FILENAME_RE.match(filename):
        raise HTTPException(status_code=404, detail="File not found")
    data = await load_bytes(filename)
    if data is None:
        raise HTTPException(status_code=404, detail="File not found")
    ext = filename.rsplit(".", 1)[1]
    return Response(
        content=data,
        media_type=_MEDIA_TYPES[ext],
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cache-Control": "public, max-age=86400",
        },
    )


# Re-export for tests that patch the uploads directory helper.
__all__ = ["admin_router", "public_router", "uploads_root"]
