"""Import backend/data/site-overrides.json into PostgreSQL.

Usage (from backend/):
    uv run python -m app.scripts.import_overrides
    uv run python -m app.scripts.import_overrides --overwrite
"""

from __future__ import annotations

import argparse
import asyncio

from app.database import SessionLocal, dispose_engine
from app.services.site_content import import_overrides_from_file, overrides_file


async def _run(overwrite: bool) -> int:
    async with SessionLocal() as session:
        count = await import_overrides_from_file(session, overwrite=overwrite)
    await dispose_engine()
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Import site overrides from JSON into PostgreSQL")
    parser.add_argument("--overwrite", action="store_true", help="Replace keys that already exist in the database")
    args = parser.parse_args()
    count = asyncio.run(_run(args.overwrite))
    print(f"Imported {count} override(s) from {overrides_file()}")


if __name__ == "__main__":
    main()
