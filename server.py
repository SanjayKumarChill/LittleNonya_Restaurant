"""Same-origin entrypoint for local checks and the Grok Build test host.

The API stays under /api/v1. Public pages, admin screens, and assets are
served from this repository. Production Alibaba Cloud hosting can keep
serving the static files and proxying /api/v1 separately.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.main import app  # noqa: E402

PUBLIC_DIRS = ("css", "js", "images", "fonts", "admin")
PUBLIC_FILES = {
    "index.html",
    "menu.html",
    "specials.html",
    "story.html",
    "experiences.html",
    "gallery.html",
    "visit.html",
    "table-qr.html",
    "table-menu.html",
    "feedback.html",
    "privacy.html",
    "favicon.ico",
    "robots.txt",
    "sitemap.xml",
}


@app.get("/")
async def home() -> FileResponse:
    return FileResponse(ROOT / "index.html")


for folder in PUBLIC_DIRS:
    app.mount(f"/{folder}", StaticFiles(directory=ROOT / folder), name=folder)


@app.get("/{page_name}")
async def public_page(page_name: str):
    if page_name in PUBLIC_FILES:
        return FileResponse(ROOT / page_name)
    return FileResponse(ROOT / "index.html", status_code=404)
