# Little Nonya (娘惹园)

Bilingual EN / 中文 website for Little Nonya, a Nyonya and Peranakan restaurant and bakery in Shanghai, plus an admin panel and FastAPI backend.

## Architecture

- Static public pages (`index.html`, `menu.html`, `specials.html`, and the other pages listed below) with a cream / emerald / gold look.
- `js/ln-api.js` and `js/ln-content.js` load menu, specials, gallery, restaurant info, copy overrides, and site settings from `/api/v1`.
- `admin/` is the dashboard. After sign-in, public pages also show Edit Mode (`js/ln-inline-edit.js`).
- `backend/` is FastAPI + SQLAlchemy + Alembic on plain PostgreSQL.
- Client copy edits are stored in PostgreSQL. Uploaded photos use Alibaba Cloud OSS in production, with a local-disk fallback for development.

Public pages load fonts from this site and call only this site’s `/api/v1` in production.

## Pages

| Path | What it is |
| --- | --- |
| `index.html` | Home |
| `menu.html` | Full menu |
| `specials.html` | Seasonal specials. A blank page is expected until the client adds specials. |
| `story.html` | Our story |
| `experiences.html` | Afternoon tea, catering, experience hall |
| `gallery.html` | Photo gallery, edited in Edit Mode |
| `visit.html` | Visit, Amap / Baidu map buttons, and enquiry form |
| `table-qr.html` | Printable table QR card |
| `table-menu.html` | Mobile menu opened from the table QR |
| `feedback.html` | Guest feedback, plus a Dianping panel when a URL is configured |
| `privacy.html` | PIPL privacy notice |
| `admin/login.html` | Admin sign-in. Bookmark this URL; the public footer does not link to it. |
| `sitemap.xml` | Public sitemap |
| `fonts/` | Self-hosted Cormorant Garamond, Outfit, and Noto Serif SC |

## Local run

1. Start PostgreSQL and configure `backend/.env` from `backend/.env.example`.
2. From `backend/`:

```bash
uv sync --dev
uv run alembic upgrade head
uv run python -m app.scripts.import_overrides
uv run uvicorn app.main:app --reload --port 8001
```

3. From the repository root:

```bash
python3 -m http.server 8000
```

Open http://localhost:8000. On localhost the pages call port 8001 for the API.

Every backend environment variable is listed in `backend/README.md`.

## Admin panel and Edit Mode

Sign in at `/admin/login.html` with the administrator email and password.

The dashboard includes branches, menu categories and items, translations, pricing, availability, specials, enquiries, feedback, site settings, users, roles, sessions, and password. The gallery is managed only in Edit Mode on the public gallery page.

Edit Mode can:

- edit page copy in English and Chinese
- create, edit, hide, and restore specials
- restore hidden built-in specials and deleted gallery photos
- edit restaurant details, hours, and social links
- set the Dianping URL and Amap / Baidu map links
- upload photos
- read the enquiry and feedback inbox

Translations saves change only the language being edited.

The session signs out after 30 minutes of inactivity by default.

## Storage

- Copy overrides and site settings: PostgreSQL tables `site_overrides` and `site_settings`.
- Import leftover JSON edits with `uv run python -m app.scripts.import_overrides`.
- Photos: set `OSS_ENDPOINT`, `OSS_BUCKET`, `OSS_ACCESS_KEY_ID`, and `OSS_ACCESS_KEY_SECRET` for Alibaba Cloud OSS. Leave them empty to store files under `backend/data/uploads` during development.
- If `OSS_PUBLIC_BASE_URL` is empty, uploaded photos are served from `/api/v1/uploads/...` on the same domain.

## Temporary same-origin test host

`server.py` serves the public pages, admin screens, and `/api/v1` together. On a Grok Build test host, set `RUN_STARTUP_MIGRATE=1` only for a local same-origin check. The published host sets `CURSOR_APP_ID`, runs migrations, and seeds the Shanghai branch from the address already on the site. This path does not replace the Alibaba Cloud Hong Kong deployment below.

## Deployment on Alibaba Cloud Hong Kong

Do not deploy from this repository change set; this section is the intended production shape.

1. Run the API on an ECS (or similar) host in Hong Kong.
2. Use ApsaraDB RDS PostgreSQL. Set `DATABASE_URL` and `DATABASE_SSL_REQUIRE` as required by the instance.
3. Create an OSS bucket in Hong Kong and set the `OSS_*` variables.
4. Serve the static files and proxy `/api/v1` to the API on the **same domain**, for example with Nginx:

```nginx
server {
  listen 443 ssl;
  server_name www.example.com;
  root /var/www/little-nonya;
  index index.html;

  location /api/v1/ {
    proxy_pass http://127.0.0.1:8001;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }

  location / {
    try_files $uri $uri/ =404;
  }
}
```

5. Terminate HTTPS on that domain and set `ADMIN_COOKIE_SECURE=true`, production CORS/admin origins, `ADMIN_PASSWORD_RESET_FRONTEND_URL`, `ADMIN_EMAIL`, and SMTP.
6. Apply `alembic upgrade head` and import overrides.
7. Hosting is outside mainland China, so an ICP filing is not required for this Hong Kong deployment.

The admin login email is `ADMIN_EMAIL=yorkyork9898@163.com`. Password-reset mail uses 163 Mail SMTP: `SMTP_HOST=smtp.163.com`, SSL port `465`, `SMTP_USERNAME` and `SMTP_FROM` set to that address, and `SMTP_PASSWORD` set to the 163 authorization code (授权码), not the mailbox password. Do not commit the authorization code.

The client still needs to provide the Dianping URL, the 163 authorization code, and OSS bucket details.

## Current public details already in the site

- Address: B1-12, Twin Lions Plaza, 399 Dong Changzhi Road, Hongkou District, Shanghai, China
- Chinese address: 上海市虹口区东长治路399号双狮汇B1—12娘惹文化馆
- Telephone: +86 19821673197
- Email: yorkyork9898@163.com
- Hours: available on request

QR codes stay as they are until the final public domain is known.
