# Little Nonya API

FastAPI backend for the Little Nonya (娘惹园) restaurant website. It uses SQLAlchemy 2.0 async, Alembic, and plain PostgreSQL.

## Architecture

- Public JSON API under `/api/v1` for menu, specials, gallery, restaurant info, site copy overrides, and public site settings.
- Enquiry and feedback forms write to PostgreSQL.
- Admin authentication uses an email + password login, an HttpOnly session cookie, and a CSRF cookie.
- Inline website copy lives in the `site_overrides` table.
- Public settings such as the Dianping URL and Amap / Baidu map links live in `site_settings`.
- Uploaded photos go to S3-compatible object storage (Alibaba Cloud OSS) when OSS is configured. Local disk is the development fallback.
- The public site should be served on the same domain as `/api/v1`.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL 14+ (ApsaraDB RDS PostgreSQL in production)

## Setup

From `backend/`:

```bash
uv sync --dev
cp .env.example .env
```

Set `DATABASE_URL` to a `postgresql+asyncpg://` URL. Then apply migrations and import any existing JSON overrides:

```bash
uv run alembic upgrade head
uv run python -m app.scripts.import_overrides
```

`import_overrides` reads `backend/data/site-overrides.json` (or `SITE_OVERRIDES_PATH`) and inserts keys that are not already in the database. Pass `--overwrite` to replace existing keys.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `APP_NAME`, `APP_ENV`, `APP_VERSION` | Process identity. `APP_ENV` is `development`, `test`, `staging`, or `production`. |
| `DATABASE_URL` | Required. `postgresql+asyncpg://...` |
| `DATABASE_SSL_REQUIRE` | Set `true` when RDS requires TLS. |
| `DB_DISABLE_STATEMENT_CACHE` | Set `true` only behind a transaction pooler. |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE` | Connection pool. |
| `CORS_ORIGINS` | Comma-separated browser origins. |
| `LOG_LEVEL` | `INFO` by default. |
| `ADMIN_EMAIL` | Administrator login and password-reset email. Use `yorkyork9898@163.com`. |
| `ADMIN_PASSWORD` | Initial administrator password. |
| `ADMIN_SESSION_IDLE_TIMEOUT_SECONDS` | Idle sign-out. Default `1800` (30 minutes). |
| `ADMIN_SESSION_DURATION_SECONDS` | Absolute session lifetime. Default `3600`. |
| `ADMIN_COOKIE_SECURE` | Must be `true` in production. |
| `ADMIN_COOKIE_SAMESITE`, `ADMIN_COOKIE_PATH`, `ADMIN_CSRF_COOKIE_PATH`, `ADMIN_COOKIE_DOMAIN` | Cookie settings. |
| `ADMIN_SESSION_COOKIE_NAME`, `ADMIN_CSRF_COOKIE_NAME`, `ADMIN_CSRF_HEADER_NAME` | Cookie and header names. |
| `ADMIN_ALLOWED_ORIGINS` | Origins allowed to call admin auth. |
| `ADMIN_LOCKOUT_THRESHOLD`, `ADMIN_LOCKOUT_DURATION_SECONDS` | Failed-login lockout. |
| `ADMIN_PASSWORD_RESET_TOKEN_TTL_MINUTES` | Reset-token lifetime. |
| `ADMIN_PASSWORD_RESET_FRONTEND_URL` | Reset page, for example `https://example.com/admin/reset-password.html`. |
| `ADMIN_RATE_LIMIT_*` | Login, forgot-password, and reset rate limits. |
| `PUBLIC_FORM_RATE_LIMIT`, `PUBLIC_FORM_RATE_LIMIT_WINDOW_SECONDS` | Enquiry and feedback limits. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Password-reset email. For 163 Mail use `smtp.163.com`, port `465`, username and from `yorkyork9898@163.com`, and the 163 authorization code (授权码) as `SMTP_PASSWORD`. |
| `SMTP_USE_SSL`, `SMTP_USE_TLS` | For 163 Mail set `SMTP_USE_SSL=true` and `SMTP_USE_TLS=false`. |
| `OSS_ENDPOINT`, `OSS_BUCKET`, `OSS_ACCESS_KEY_ID`, `OSS_ACCESS_KEY_SECRET` | Alibaba Cloud OSS (S3-compatible). |
| `OSS_PUBLIC_BASE_URL` | Optional public OSS or CDN base URL. Leave empty to serve photos from `/api/v1/uploads/...`. |
| `OSS_REGION`, `OSS_PREFIX` | OSS region and object prefix. Hong Kong region is `oss-cn-hongkong`. |
| `UPLOADS_DIR`, `UPLOADS_PUBLIC_BASE_URL`, `UPLOADS_MAX_BYTES` | Local-disk fallback and upload size limit. |
| `SITE_OVERRIDES_PATH` | Optional path to the JSON file used by the import script. |
| `DIANPING_URL` | Default Dianping review URL. Empty hides the public panel. |
| `MAP_QUERY_ZH`, `MAP_AMAP_URL`, `MAP_BAIDU_URL`, `ADDRESS_ZH` | Default Chinese map search text, optional map URL overrides, and Chinese address. |

Production also requires a non-localhost CORS/admin origin list, secure cookies, an HTTPS reset URL, a real `ADMIN_EMAIL`, and SMTP.

## Run locally

```bash
uv run uvicorn app.main:app --reload --port 8001
```

- Health: http://127.0.0.1:8001/api/v1/health
- Database health: http://127.0.0.1:8001/api/v1/health/db

Serve the static site from the repository root on port 8000. On localhost the pages call `http://localhost:8001/api/v1`.

## Admin login and reset

1. Open `/admin/login.html`.
2. Sign in with `ADMIN_EMAIL` (`yorkyork9898@163.com`) and the current password.
3. Use **Forgot password?** to send a reset email. The link opens `/admin/reset-password.html`.

To send that reset email through 163 Mail, set:

```bash
SMTP_HOST=smtp.163.com
SMTP_PORT=465
SMTP_USERNAME=yorkyork9898@163.com
SMTP_FROM=yorkyork9898@163.com
SMTP_USE_SSL=true
SMTP_USE_TLS=false
SMTP_PASSWORD=the-163-authorization-code
```

`SMTP_PASSWORD` is the 163 authorization code (授权码) generated in the 163 mailbox settings. It is not the mailbox login password. Do not commit the authorization code.

A failed login always shows `Invalid email or password`.

The admin session ends after `ADMIN_SESSION_IDLE_TIMEOUT_SECONDS` of inactivity. The admin panel and Edit Mode use the same timeout.

## Tests

```bash
uv run pytest -q
```

## Notes

- Do not commit `.env` or real credentials.
- Hosting is planned for Alibaba Cloud Hong Kong with RDS PostgreSQL and OSS. The backend does not use Supabase services.
