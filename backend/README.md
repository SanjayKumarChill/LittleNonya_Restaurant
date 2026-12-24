# Little Nonya Backend (Phase 3.2)

Backend foundation for the Little Nonya restaurant website using async PostgreSQL (Supabase) with SQLAlchemy 2.0 + asyncpg, a DB health endpoint, and Alembic async configuration.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)

## Setup

From the `backend/` directory:

```powershell
uv sync --dev
Copy-Item .env.example .env
```

Set `DATABASE_URL` in `.env` to your Supabase PostgreSQL URL using the `postgresql+asyncpg://` scheme (use the **Session pooler** URI on IPv4 networks, placeholder only in `.env.example`):

```text
DATABASE_URL=postgresql+asyncpg://postgres.PROJECT_REF:PASSWORD@aws-0-REGION.pooler.supabase.com:5432/postgres?ssl=require
```

## Environment Variables

- `APP_NAME`, `APP_ENV`, `APP_VERSION`
- `DATABASE_URL` (required format: `postgresql+asyncpg://...`)
- `CORS_ORIGINS`, `LOG_LEVEL`
- `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`

## Run (Development)

```powershell
uv run uvicorn app.main:app --reload --port 8001
```

## URLs

- Swagger UI: http://127.0.0.1:8001/docs
- Health check: http://127.0.0.1:8001/api/v1/health
- DB health check: http://127.0.0.1:8001/api/v1/health/db

## Tests

```powershell
uv run pytest -q
```

## Notes

- Phase 3.2 only: no database tables, no initial schema migration, no business APIs.
- DB connectivity uses `SELECT 1`; `/api/v1/health/db` returns 200 when connected, 503 when unavailable.
- Alembic is configured for async SQLAlchemy (`migrations/env.py`) but no migrations are generated/run in this phase.
- Never commit `.env` or real credentials.
