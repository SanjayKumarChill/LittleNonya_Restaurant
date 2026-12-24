# Little Nonya PostgreSQL Database Schema Design

## Phase 3.3 — Design-only specification

This document defines the complete logical PostgreSQL schema for Little Nonya. It is a design artifact only: no SQLAlchemy models, tables, migrations, seed data, or application code are created in this phase.

### Scope confirmation

- Target database: PostgreSQL 18.7 on Neon.
- Development project: `falling-poetry-96151194`.
- Development branch: `br-sweet-sky-bif2wss8`.
- Database: `neondb`.
- Region: `aws-ap-southeast-1`.
- Existing backend: FastAPI + SQLAlchemy 2.0 async + asyncpg + Alembic configuration with no migration versions.
- Existing Phase 3.2 state: `backend/README.md:52-54` explicitly states no database tables or initial schema migration; `backend/migrations/env.py:20-21` still has `target_metadata = None`.

### Source-of-truth notes

The schema is based on the existing repository, not invented business data:

- `menu.html:88-98` and the eight `section.menu-block` elements define eight live menu categories. The 48 dish cards are duplicated in `menu.html` and `table-menu.html`. Category counts are: `mains` 7, `kueh` 15, `desserts` 3, `seafood` 7, `bakery` 5, `waffles` 4, `plates` 6, `drinks` 1.
- Dish cards contain bilingual names, bilingual descriptions, and image paths, but no prices or stable item codes (`menu.html:106-121`; `js/site.js:145-147` uses an explicit "price to be confirmed" placeholder).
- `specials.html:89-205` contains a Christmas poster-only collection and six 紫韵南洋 / Ube items with bilingual names and images. No prices or dates are supplied.
- `gallery.html:90-356` contains 34 photographs: 15 room/storefront images and 19 kitchen/menu photographs. Alt/caption text is inconsistently bilingual.
- Language handling is static attribute swapping in `js/site.js:75-107`. HTML uses `lang="en"` and `lang="zh-Hans"`; the UI toggle stores `zh` in `localStorage`. The canonical database language codes in this design are `en` and `zh-Hans`.
- `visit.html:84-143` and `feedback.html:70-98` are prototype forms. No real address, telephone, email, WhatsApp number, opening hours, map link, social URL, or Google review link is present.
- `story.html:164-179` contains narrative city mentions but these are not confirmed operational branch records.
- No `backend/docs/` directory, SQL files, ORM models, or Alembic versions existed before this phase.

---

## 1. Project overview

Little Nonya is a bilingual restaurant website for a mainland China main restaurant and a Singapore branch. The database must model:

1. Branch-specific operational data, contact details, hours, currency and timezone.
2. Administrator accounts, server-side sessions, roles and audit history.
3. Reservation enquiries with explicit non-booking semantics.
4. Customer feedback with moderation and publication control.
5. A canonical bilingual menu with branch-specific pricing and availability.
6. Seasonal collections and bilingual special items.
7. Gallery images with optional branch scope and bilingual alt text.
8. Social and review links per branch.

The design uses UUID primary keys, `TIMESTAMPTZ` for absolute timestamps, `DATE`/`TIME` for local business dates and times, `NUMERIC` for money, foreign keys for referential integrity, and database-level checks where validity is knowable without current application state.

### Design principles

- **Branch is the tenant boundary for operations.** Menu prices, availability, enquiries, feedback, hours and social links are always scoped to a restaurant branch.
- **Content is brand-level unless scoped.** Categories, items, translations and special collections are brand-level; branch overrides live in dedicated tables.
- **Translations are rows, not columns.** This avoids nullable language-specific columns and allows future languages.
- **Money is never floating point.** All prices use `NUMERIC(10,2)` with an explicit currency code.
- **Local times are branch-local.** `DATE` and `TIME WITHOUT TIME ZONE` are interpreted using `restaurants.timezone_name`.
- **No hard deletes on governed or historical records.** Use soft deletion for content and retention jobs for personal data.
- **No secrets or card data.** The schema stores password hashes and session-token hashes only; image references are object-storage URLs.

---

## 2. Entity relationship explanation

### Core relationship map

- A `restaurant` has many `restaurant_opening_hours`, `enquiries`, `feedback`, `menu_prices`, `menu_item_availability`, `special_item_prices`, `special_item_availability`, `gallery_images` and `social_links`.
- A `menu_category` has many translations and many `menu_items`.
- A `menu_item` has many translations, many branch prices and many branch availability windows.
- A `special_collection` has many translations and many `special_items`; a `special_item` has translations and optional branch price/availability overrides.
- An `admin_user` has one role, many sessions and many audit-log entries.
- Roles and permissions are joined through `admin_role_permissions`.
- `currencies` and `languages` are lookup tables referenced throughout.

### Cardinalities

| Relationship | Cardinality | Notes |
|---|---:|---|
| `restaurants` → `restaurant_opening_hours` | 1 : 0..many | Multiple periods per weekday; closed days explicit. |
| `restaurants` → `enquiries` | 1 : 0..many | Every enquiry belongs to exactly one branch. |
| `restaurants` → `feedback` | 1 : 0..many | Feedback is branch-scoped. |
| `restaurants` → `menu_prices` | 1 : 0..many | Branch-specific price history. |
| `menu_items` → `menu_prices` | 1 : 0..many | Item price differs by branch and effective date. |
| `menu_items` → `menu_item_availability` | 1 : 0..many | Branch-specific availability. |
| `menu_categories` → `menu_items` | 1 : 0..many | Item has one canonical category. |
| `menu_categories` → `menu_category_translations` | 1 : 1..many | At least `en`; `zh-Hans` expected. |
| `menu_items` → `menu_item_translations` | 1 : 1..many | At least `en`; `zh-Hans` expected. |
| `special_collections` → `special_collection_translations` | 1 : 1..many | Bilingual collection copy. |
| `special_collections` → `special_items` | 1 : 0..many | Christmas and Ube collections are expected sources. |
| `special_items` → `special_item_translations` | 1 : 1..many | Bilingual special item copy. |
| `special_items` → `special_item_prices` | 1 : 0..many | Optional branch overrides. |
| `special_items` → `special_item_availability` | 1 : 0..many | Optional branch overrides. |
| `restaurants` → `gallery_images` | 1 : 0..many | `restaurant_id` is nullable for shared brand images. |
| `gallery_images` → `gallery_image_translations` | 1 : 0..many | Bilingual alt text where supplied. |
| `restaurants` → `social_links` | 1 : 0..many | One active link per platform per branch. |
| `admin_roles` → `admin_users` | 1 : 0..many | Each user has one role. |
| `admin_users` → `admin_sessions` | 1 : 0..many | Multiple devices/sessions per admin. |
| `admin_users` → `admin_password_reset_tokens` | 1 : 0..many | Short-lived, single-use password-reset credentials. |
| `admin_roles` → `admin_permissions` | many : many | Via `admin_role_permissions`. |
| `admin_users` → `admin_audit_logs` | 1 : 0..many | Append-only audit records. |
| `currencies` → `restaurants` | 1 : 0..many | CNY or SGD expected. |
| `languages` → translation tables | 1 : 0..many | `en` and `zh-Hans` expected. |

### Deletion policy matrix

| Table group | Policy | Rationale |
|---|---|---|
| `currencies`, `languages`, `admin_roles`, `admin_permissions` | Restrict hard deletion while referenced | Reference data must remain stable. |
| `restaurants`, `menu_categories`, `menu_items`, `special_collections`, `special_items`, `gallery_images`, `social_links` | Soft deletion via `deleted_at` plus `is_active`/`is_published` | Preserves history and avoids broken public URLs. |
| `restaurant_opening_hours`, translation tables, `menu_prices`, `menu_item_availability`, `special_item_prices`, `special_item_availability`, `gallery_image_translations`, `admin_role_permissions` | Cascade only when the owning parent is physically purged | These are child-owned records. |
| `enquiries`, `feedback`, `admin_users`, `admin_sessions`, `admin_password_reset_tokens`, `admin_audit_logs` | No application hard delete; retention/anonymization jobs only | Personal data, authentication integrity and auditability. |
| Child records of `restaurants` | Parent physical deletion restricted until children are archived/purged | Prevents accidental loss of operational history. |

---

## 3. Complete table definitions

Common conventions for every table below:

- `id UUID PRIMARY KEY DEFAULT gen_random_uuid()` unless a natural composite key is defined.
- `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`.
- `updated_at TIMESTAMPTZ NOT NULL DEFAULT now()`, maintained by a database trigger or trusted application layer.
- `deleted_at TIMESTAMPTZ NULL` appears only on soft-deletable content tables.
- Text length checks use `char_length(trim(value))`.
- URL checks require `https://` because all images, maps and social links must be TLS-served.
- Foreign keys use `ON DELETE RESTRICT` unless the table is explicitly child-owned, in which case `ON DELETE CASCADE` is documented.
- Cross-border personal-data tables use a composite FK to `(restaurants.id, restaurants.country_code)` so the stored region must match the branch country.

### 3.1 `currencies` (supporting lookup)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `currency_code` | `CHAR(3)` | No | PK | ISO 4217; expected `CNY`, `SGD`. |
| `currency_name` | `VARCHAR(80)` | No | | English display name. |
| `minor_unit_digits` | `SMALLINT` | No | | `2` for CNY/SGD. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |

Constraints:

- `currency_code ~ '^[A-Z]{3}$'`.
- `minor_unit_digits BETWEEN 0 AND 4`.
- Unique on `currency_name` case-insensitively.

### 3.2 `languages` (supporting lookup)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `language_code` | `VARCHAR(10)` | No | PK | BCP 47; expected `en`, `zh-Hans`. |
| `display_name` | `VARCHAR(80)` | No | | e.g. English, Simplified Chinese. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |

Constraints:

- `language_code IN ('en', 'zh-Hans')` for Phase 3.3. Additional codes require a reviewed change.
- Unique on `display_name` case-insensitively.

### 3.3 `restaurants`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | Generated UUID. |
| `branch_name` | `VARCHAR(120)` | No | | Public/internal branch label. |
| `branch_code` | `VARCHAR(32)` | No | UQ | Lowercase slug, e.g. pattern-based stable code. |
| `country_code` | `CHAR(2)` | No | | `CN` or `SG`. |
| `city` | `VARCHAR(120)` | Yes | | Unknown until branch data is confirmed. |
| `address` | `TEXT` | Yes | | Full local-language address where available. |
| `phone` | `VARCHAR(40)` | Yes | | Display phone; not used for auth. |
| `whatsapp` | `VARCHAR(40)` | Yes | | WhatsApp number or approved business number. |
| `email` | `VARCHAR(255)` | Yes | | Public contact email. |
| `currency_code` | `CHAR(3)` | No | FK → `currencies.currency_code` | CNY for CN, SGD for SG. |
| `timezone_name` | `VARCHAR(64)` | No | | IANA timezone. |
| `google_maps_url` | `TEXT` | Yes | | HTTPS URL only. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `UNIQUE (branch_code)`.
- `UNIQUE (id, country_code)` to support region-safe composite FKs.
- `UNIQUE (id, currency_code)` to support currency-safe composite FKs.
- `branch_code ~ '^[a-z0-9][a-z0-9-]{1,30}$'`.
- `country_code IN ('CN', 'SG')`.
- `(country_code = 'CN' AND timezone_name = 'Asia/Shanghai') OR (country_code = 'SG' AND timezone_name = 'Asia/Singapore')`.
- `(country_code = 'CN' AND currency_code = 'CNY') OR (country_code = 'SG' AND currency_code = 'SGD')`.
- `email IS NULL OR char_length(trim(email)) BETWEEN 3 AND 255`.
- `google_maps_url IS NULL OR google_maps_url ~ '^https://'`.
- `deleted_at IS NULL OR is_active = false`.

Indexes:

- Partial unique on `lower(branch_code)` where `deleted_at IS NULL`.
- Partial index on `(country_code, city, is_active)` where `deleted_at IS NULL`.
- Index on `deleted_at`.

### 3.4 `restaurant_opening_hours` (supporting table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Child-owned; cascade on physical parent purge. |
| `day_of_week` | `SMALLINT` | No | | ISO: `1` Monday … `7` Sunday. |
| `opens_at` | `TIME WITHOUT TIME ZONE` | Yes | | Local branch time. |
| `closes_at` | `TIME WITHOUT TIME ZONE` | Yes | | Local branch time. |
| `closes_next_day` | `BOOLEAN` | No | | Default `false`; supports overnight service. |
| `is_closed` | `BOOLEAN` | No | | Default `false`. |
| `valid_from` | `DATE` | No | | Start of operating-period rule. |
| `valid_until` | `DATE` | Yes | | Inclusive; `NULL` means open-ended. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `day_of_week BETWEEN 1 AND 7`.
- `valid_until IS NULL OR valid_until >= valid_from`.
- `is_closed = true` implies `opens_at IS NULL AND closes_at IS NULL`.
- `is_closed = false` implies `opens_at IS NOT NULL AND closes_at IS NOT NULL`.
- `closes_next_day = true OR closes_at > opens_at`.
- Unique on `(restaurant_id, day_of_week, valid_from, opens_at, closes_at)` with null-safe expression handling.
- Recommended optional `EXCLUDE` constraint using `daterange(valid_from, valid_until, '[]')` to prevent overlapping periods for the same restaurant and weekday. This requires `btree_gist`; if the extension is not approved, enforce non-overlap in the write path and a scheduled integrity check.

Indexes:

- `(restaurant_id, day_of_week, valid_from DESC)`.
- Partial index on `(restaurant_id, is_closed)` where `is_closed = false`.

### 3.5 `admin_roles` (supporting lookup)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `role_code` | `VARCHAR(32)` | No | PK | Stable machine code. |
| `role_name` | `VARCHAR(120)` | No | | Display name. |
| `description` | `TEXT` | Yes | | |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `role_code ~ '^[a-z][a-z0-9_]{2,31}$'`.
- Unique on `role_name` case-insensitively.

Expected role codes require confirmation; suggested set: `owner`, `manager`, `content_editor`, `reservation_coordinator`, `analyst`, `readonly`.

### 3.6 `admin_permissions` (supporting lookup)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `permission_code` | `VARCHAR(64)` | No | PK | e.g. `menu.write`, `enquiry.update`. |
| `description` | `TEXT` | Yes | | |
| `is_active` | `BOOLEAN` | No | | Default `true`. |

Constraints:

- `permission_code ~ '^[a-z][a-z0-9._-]{2,63}$'`.

### 3.7 `admin_role_permissions` (supporting join)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `role_code` | `VARCHAR(32)` | No | PK, FK → `admin_roles.role_code` | |
| `permission_code` | `VARCHAR(64)` | No | PK, FK → `admin_permissions.permission_code` | |

Constraints:

- Composite primary key `(role_code, permission_code)`.
- Cascade on physical parent purge for both FKs.

### 3.8 `admin_users`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `username` | `VARCHAR(64)` | No | UQ | Case-insensitive unique. |
| `email` | `VARCHAR(255)` | No | UQ | Case-insensitive unique. |
| `password_hash` | `VARCHAR(255)` | No | | Argon2id encoded hash only. |
| `role_code` | `VARCHAR(32)` | No | FK → `admin_roles.role_code` | RBAC role. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `last_login_at` | `TIMESTAMPTZ` | Yes | | Updated on successful login. |
| `failed_login_count` | `INTEGER` | No | | Default `0`; supports lockout. |
| `locked_until` | `TIMESTAMPTZ` | Yes | | Temporary lockout. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- Partial unique on `lower(username)` where `is_active = true`.
- Partial unique on `lower(email)` where `is_active = true`.
- `password_hash LIKE '$argon2id$%'` and `char_length(password_hash) BETWEEN 20 AND 255`.
- `failed_login_count >= 0`.
- `locked_until IS NULL OR locked_until > created_at`.
- No plaintext password column exists and no password value is ever stored elsewhere.

Indexes:

- `(role_code, is_active)`.
- `(last_login_at DESC)`.

### 3.9 `admin_sessions`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `admin_user_id` | `UUID` | No | FK → `admin_users.id` | |
| `session_token_hash` | `CHAR(64)` | No | UQ | SHA-256/HMAC hex hash; raw token never stored. |
| `expires_at` | `TIMESTAMPTZ` | No | | Server-side expiry. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `revoked_at` | `TIMESTAMPTZ` | Yes | | Logout/revocation. |

Constraints:

- `session_token_hash ~ '^[0-9a-f]{64}$'`.
- `expires_at > created_at`.
- `revoked_at IS NULL OR revoked_at >= created_at`.
- Foreign key uses `ON DELETE RESTRICT`; inactive admins are retained for audit.

Indexes:

- Unique on `session_token_hash`.
- `(admin_user_id, created_at DESC)`.
- Partial index on `expires_at` where `revoked_at IS NULL`.
- Partial index on `admin_user_id` where `revoked_at IS NULL`.

### 3.10 `admin_password_reset_tokens`

Short-lived, single-use password-reset credentials for administrator accounts. The
raw reset token is generated only for delivery and is never stored; PostgreSQL
stores its lowercase SHA-256 hexadecimal digest in `token_hash`.

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `admin_user_id` | `UUID` | No | FK → `admin_users.id` | `ON DELETE RESTRICT`. |
| `token_hash` | `CHAR(64)` | No | UQ | Lowercase SHA-256 hexadecimal digest. |
| `expires_at` | `TIMESTAMPTZ` | No | | Reset credential expiry. |
| `created_at` | `TIMESTAMPTZ` | No | | Server-generated. |
| `used_at` | `TIMESTAMPTZ` | Yes | | Set once when the token is consumed. |
| `revoked_at` | `TIMESTAMPTZ` | Yes | | Explicit invalidation before expiry. |

Constraints:

- `token_hash ~ '^[0-9a-f]{64}$'`.
- `expires_at > created_at`.
- `used_at IS NULL OR used_at >= created_at`.
- `revoked_at IS NULL OR revoked_at >= created_at`.
- The foreign key uses `ON DELETE RESTRICT` to preserve authentication integrity.

Indexes:

- Unique on `token_hash`.
- `(admin_user_id, created_at DESC)` for administrator history.
- Partial `(admin_user_id, expires_at)` where `used_at IS NULL AND revoked_at IS NULL` for active-token lookup and expiry maintenance.

Lifecycle:

- A reset request creates a short-lived row only for an eligible active administrator.
- A reset operation must atomically require an unused, unrevoked, unexpired row and set `used_at`.
- Password update, token consumption, session revocation and the audit event belong in one transaction.
- Expired, used and revoked rows are retained until an approved retention job removes them.

### 3.11 `admin_audit_logs` (supporting audit table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `admin_user_id` | `UUID` | Yes | FK → `admin_users.id` | `NULL` for system actions. |
| `restaurant_id` | `UUID` | Yes | FK → `restaurants.id` | Scope when applicable. |
| `action_code` | `VARCHAR(64)` | No | | e.g. `enquiry.status_changed`. |
| `entity_type` | `VARCHAR(64)` | No | | Table/logical entity affected. |
| `entity_id` | `UUID` | Yes | | Affected row UUID. |
| `before_json` | `JSONB` | Yes | | Redacted before-state; no secrets. |
| `after_json` | `JSONB` | Yes | | Redacted after-state; no secrets. |
| `ip_address` | `INET` | Yes | | Request source. |
| `user_agent` | `TEXT` | Yes | | Truncated to safe length by application. |
| `created_at` | `TIMESTAMPTZ` | No | | Append-only event time. |

Constraints:

- Append-only: no application update or delete.
- `action_code ~ '^[a-z][a-z0-9._-]{2,63}$'`.
- `char_length(action_code) <= 64` and `char_length(entity_type) <= 64`.
- Audit payloads must exclude passwords, session tokens, raw consent blobs and card data.

Indexes:

- `(created_at DESC)`.
- `(admin_user_id, created_at DESC)`.
- `(entity_type, entity_id, created_at DESC)`.
- `(restaurant_id, created_at DESC)`.

### 3.12 `enquiries`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `data_region_code` | `CHAR(2)` | No | Composite FK → `restaurants(id, country_code)` | Must match branch country. |
| `customer_name` | `VARCHAR(120)` | No | | |
| `email` | `VARCHAR(255)` | No | | Required for reply path. |
| `phone` | `VARCHAR(40)` | Yes | | |
| `preferred_date` | `DATE` | Yes | | Branch-local date. |
| `preferred_time` | `TIME WITHOUT TIME ZONE` | Yes | | Branch-local time. |
| `party_size` | `SMALLINT` | Yes | | Enquiry only; no table inventory. |
| `customer_message` | `TEXT` | No | | |
| `preferred_contact_method` | `VARCHAR(24)` | No | | `email`, `phone`, `whatsapp`, `sms`, `none`. |
| `language_code` | `VARCHAR(10)` | No | FK → `languages.language_code` | Customer's language. |
| `status` | `VARCHAR(24)` | No | | Workflow status. |
| `admin_notes` | `TEXT` | Yes | | Internal only. |
| `dedupe_key` | `CHAR(64)` | Yes | | Application-generated SHA-256 fingerprint. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `UNIQUE (restaurant_id, data_region_code)` pair enforced through composite FK to `restaurants(id, country_code)`.
- `data_region_code IN ('CN', 'SG')`.
- `char_length(trim(customer_name)) BETWEEN 1 AND 120`.
- `email ~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$'`.
- `preferred_date IS NULL AND preferred_time IS NULL OR preferred_date IS NOT NULL AND preferred_time IS NOT NULL`.
- `party_size IS NULL OR party_size BETWEEN 1 AND 20`.
- `char_length(trim(customer_message)) BETWEEN 1 AND 4000`.
- `preferred_contact_method IN ('email', 'phone', 'whatsapp', 'sms', 'none')`.
- `status IN ('pending', 'confirmed', 'declined', 'cancelled', 'completed')`.
- `admin_notes IS NULL OR char_length(trim(admin_notes)) <= 4000`.
- `dedupe_key IS NULL OR dedupe_key ~ '^[0-9a-f]{64}$'`.
- `confirmed` is an administrative workflow outcome; it does not create inventory, hold a table, or send automatic confirmation.

Indexes:

- `(restaurant_id, status, created_at DESC)`.
- `(restaurant_id, preferred_date, preferred_time)`.
- `(email)` and partial `(phone)` for operator lookup.
- `(dedupe_key, restaurant_id, created_at DESC)` for duplicate-enquiry review.
- `(data_region_code, created_at DESC)` for regional retention jobs.

### 3.13 `feedback`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `data_region_code` | `CHAR(2)` | No | Composite FK → `restaurants(id, country_code)` | Must match branch country. |
| `customer_name` | `VARCHAR(120)` | Yes | | Optional. |
| `rating` | `SMALLINT` | No | | `1`..`5`. |
| `feedback_message` | `TEXT` | No | | Public or internal depending on status. |
| `visit_date` | `DATE` | Yes | | Optional; branch-local date. |
| `language_code` | `VARCHAR(10)` | No | FK → `languages.language_code` | |
| `publication_status` | `VARCHAR(24)` | No | | `hidden`, `published`, `archived`. |
| `admin_response` | `TEXT` | Yes | | Optional moderator reply. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `data_region_code IN ('CN', 'SG')`.
- `rating BETWEEN 1 AND 5`.
- `char_length(trim(feedback_message)) BETWEEN 10 AND 2000`.
- `customer_name IS NULL OR char_length(trim(customer_name)) BETWEEN 1 AND 120`.
- `admin_response IS NULL OR char_length(trim(admin_response)) BETWEEN 1 AND 2000`.
- `publication_status IN ('hidden', 'published', 'archived')`.
- Publication approval is an application workflow: a `published` row may have no response, but any response displayed publicly requires moderator approval. The database stores `publication_status` and `admin_response` without conflating them.

Indexes:

- `(restaurant_id, publication_status, created_at DESC)`.
- `(restaurant_id, rating, created_at DESC)`.
- `(visit_date)` partial where `visit_date IS NOT NULL`.
- `(data_region_code, created_at DESC)`.

### 3.14 `menu_categories`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `category_code` | `VARCHAR(32)` | No | UQ | Stable code from frontend groups. |
| `sort_order` | `INTEGER` | No | | Lower first. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `category_code ~ '^[a-z][a-z0-9-]{1,30}$'`.
- `sort_order >= 0`.
- `deleted_at IS NULL OR is_active = false`.

Source categories to seed later, pending confirmation: `mains` (7), `kueh` (15), `desserts` (3), `seafood` (7), `bakery` (5), `waffles` (4), `plates` (6), `drinks` (1). The frontend `all` filter is a UI construct, not a category.

Indexes:

- Partial unique on `lower(category_code)` where `deleted_at IS NULL`.
- `(is_active, sort_order)` partial where `deleted_at IS NULL`.

### 3.15 `menu_category_translations`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `category_id` | `UUID` | No | PK, FK → `menu_categories.id` | |
| `language_code` | `VARCHAR(10)` | No | PK, FK → `languages.language_code` | |
| `name` | `VARCHAR(120)` | No | | Public category name. |
| `description` | `TEXT` | Yes | | Optional category blurb. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- Composite primary key `(category_id, language_code)`.
- `char_length(trim(name)) BETWEEN 1 AND 120`.
- `description IS NULL OR char_length(trim(description)) <= 1000`.
- Unique on `(category_id, language_code, lower(name))`.
- Expected languages: `en` and `zh-Hans`; at least one row per active category.

### 3.16 `menu_items`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `item_code` | `VARCHAR(64)` | No | UQ | Stable canonical code. |
| `category_id` | `UUID` | No | FK → `menu_categories.id` | Exactly one category. |
| `image_url` | `TEXT` | Yes | | Object-storage HTTPS URL. |
| `availability_status` | `VARCHAR(24)` | No | | Brand-level lifecycle status. |
| `sort_order` | `INTEGER` | No | | Lower first within category. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `item_code ~ '^[a-z0-9][a-z0-9-]{1,62}$'`.
- `availability_status IN ('active', 'temporarily_unavailable', 'discontinued')`.
- `sort_order >= 0`.
- `image_url IS NULL OR image_url ~ '^https://'`.
- `deleted_at IS NULL OR availability_status = 'discontinued'`.
- Category FK uses `ON DELETE RESTRICT`.

Indexes:

- Partial unique on `lower(item_code)` where `deleted_at IS NULL`.
- `(category_id, sort_order)` partial where `deleted_at IS NULL`.
- `(availability_status, sort_order)`.

### 3.17 `menu_item_translations`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `item_id` | `UUID` | No | PK, FK → `menu_items.id` | |
| `language_code` | `VARCHAR(10)` | No | PK, FK → `languages.language_code` | |
| `name` | `VARCHAR(160)` | No | | English or Chinese item name. |
| `description` | `TEXT` | Yes | | Bilingual description. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- Composite primary key `(item_id, language_code)`.
- `char_length(trim(name)) BETWEEN 1 AND 160`.
- `description IS NULL OR char_length(trim(description)) <= 2000`.
- Unique on `(item_id, language_code, lower(name))`.
- At least one translation per active item; `en` and `zh-Hans` expected.

### 3.18 `menu_prices`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `menu_item_id` | `UUID` | No | FK → `menu_items.id` | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `currency_code` | `CHAR(3)` | No | Composite FK → `restaurants(id, currency_code)` | Must match branch currency. |
| `price` | `NUMERIC(10,2)` | No | | Positive monetary amount. |
| `effective_from` | `DATE` | No | | Inclusive. |
| `effective_until` | `DATE` | Yes | | Inclusive; `NULL` means current/open-ended. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `price > 0`.
- `effective_until IS NULL OR effective_until >= effective_from`.
- `UNIQUE (menu_item_id, restaurant_id, currency_code, effective_from)`.
- Composite FK `(restaurant_id, currency_code)` → `restaurants(id, currency_code)`.
- Recommended optional exclusion constraint using `daterange(effective_from, effective_until, '[]')` to prevent overlapping active price periods for the same item and branch. If `btree_gist` is unavailable, enforce in the write path and validate with a scheduled integrity check.

Indexes:

- `(restaurant_id, currency_code, is_active, effective_from DESC)`.
- `(menu_item_id, restaurant_id, effective_from DESC, effective_until DESC)`.
- `(effective_until)` partial where `is_active = true`.

### 3.19 `menu_item_availability` (supporting table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `menu_item_id` | `UUID` | No | FK → `menu_items.id` | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `is_available` | `BOOLEAN` | No | | Branch-level flag. |
| `reason_code` | `VARCHAR(40)` | Yes | | e.g. `sold_out`, `seasonal`, `supplier_issue`. |
| `effective_from` | `DATE` | No | | Inclusive. |
| `effective_until` | `DATE` | Yes | | Inclusive; `NULL` means open-ended. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `effective_until IS NULL OR effective_until >= effective_from`.
- `reason_code IS NULL OR reason_code ~ '^[a-z][a-z0-9_-]{1,38}$'`.
- `UNIQUE (menu_item_id, restaurant_id, effective_from)`.
- An item with no row for a branch inherits `menu_items.availability_status = 'active'` but must not inherit a price; a visible price row is required for public display.

Indexes:

- `(restaurant_id, is_available, effective_from DESC)`.
- `(menu_item_id, restaurant_id, effective_from DESC)`.

### 3.20 `special_collections`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `collection_code` | `VARCHAR(48)` | No | UQ | Stable code; exact codes TBD. |
| `start_date` | `DATE` | Yes | | Brand-local start. |
| `end_date` | `DATE` | Yes | | Inclusive end. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `sort_order` | `INTEGER` | No | | Lower first. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `collection_code ~ '^[a-z0-9][a-z0-9-]{1,46}$'`.
- `end_date IS NULL OR start_date IS NULL OR end_date >= start_date`.
- `sort_order >= 0`.
- `deleted_at IS NULL OR is_active = false`.

Indexes:

- Partial unique on `lower(collection_code)` where `deleted_at IS NULL`.
- `(is_active, start_date, end_date, sort_order)`.

### 3.21 `special_collection_translations`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `collection_id` | `UUID` | No | PK, FK → `special_collections.id` | |
| `language_code` | `VARCHAR(10)` | No | PK, FK → `languages.language_code` | |
| `title` | `VARCHAR(160)` | No | | Bilingual collection title. |
| `description` | `TEXT` | Yes | | Bilingual collection copy. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- Composite primary key `(collection_id, language_code)`.
- `char_length(trim(title)) BETWEEN 1 AND 160`.
- `description IS NULL OR char_length(trim(description)) <= 2000`.
- Unique on `(collection_id, language_code, lower(title))`.

### 3.22 `special_items`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `collection_id` | `UUID` | No | FK → `special_collections.id` | |
| `item_code` | `VARCHAR(64)` | No | UQ | Stable special item code. |
| `image_url` | `TEXT` | Yes | | Object-storage HTTPS URL. |
| `default_price` | `NUMERIC(10,2)` | Yes | | Reference price only; branch overrides authoritative. |
| `default_currency_code` | `CHAR(3)` | Yes | FK → `currencies.currency_code` | Must be present when price is present. |
| `availability_status` | `VARCHAR(24)` | No | | Brand-level status. |
| `sort_order` | `INTEGER` | No | | Lower first. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `item_code ~ '^[a-z0-9][a-z0-9-]{1,62}$'`.
- `default_price IS NULL OR default_price > 0`.
- `(default_price IS NULL AND default_currency_code IS NULL) OR (default_price IS NOT NULL AND default_currency_code IS NOT NULL)`.
- `availability_status IN ('available', 'unavailable', 'on_request', 'discontinued')`.
- `sort_order >= 0`.
- `image_url IS NULL OR image_url ~ '^https://'`.
- `deleted_at IS NULL OR availability_status = 'discontinued'`.

Indexes:

- Partial unique on `lower(item_code)` where `deleted_at IS NULL`.
- `(collection_id, sort_order)` partial where `deleted_at IS NULL`.
- `(availability_status, sort_order)`.

### 3.23 `special_item_translations` (supporting table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `special_item_id` | `UUID` | No | PK, FK → `special_items.id` | |
| `language_code` | `VARCHAR(10)` | No | PK, FK → `languages.language_code` | |
| `name` | `VARCHAR(160)` | No | | Bilingual special name. |
| `description` | `TEXT` | Yes | | Bilingual special description. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- Composite primary key `(special_item_id, language_code)`.
- `char_length(trim(name)) BETWEEN 1 AND 160`.
- `description IS NULL OR char_length(trim(description)) <= 2000`.
- Unique on `(special_item_id, language_code, lower(name))`.

### 3.24 `special_item_prices` (supporting table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `special_item_id` | `UUID` | No | FK → `special_items.id` | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `currency_code` | `CHAR(3)` | No | Composite FK → `restaurants(id, currency_code)` | Must match branch currency. |
| `price` | `NUMERIC(10,2)` | No | | Positive amount. |
| `effective_from` | `DATE` | No | | Inclusive. |
| `effective_until` | `DATE` | Yes | | Inclusive/open-ended. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `price > 0`.
- `effective_until IS NULL OR effective_until >= effective_from`.
- `UNIQUE (special_item_id, restaurant_id, currency_code, effective_from)`.
- Composite FK `(restaurant_id, currency_code)` → `restaurants(id, currency_code)`.

Indexes:

- `(restaurant_id, currency_code, is_active, effective_from DESC)`.
- `(special_item_id, restaurant_id, effective_from DESC)`.

### 3.25 `special_item_availability` (supporting table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `special_item_id` | `UUID` | No | FK → `special_items.id` | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `is_available` | `BOOLEAN` | No | | Branch-level flag. |
| `reason_code` | `VARCHAR(40)` | Yes | | Optional reason. |
| `effective_from` | `DATE` | No | | Inclusive. |
| `effective_until` | `DATE` | Yes | | Inclusive/open-ended. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- `effective_until IS NULL OR effective_until >= effective_from`.
- `reason_code IS NULL OR reason_code ~ '^[a-z][a-z0-9_-]{1,38}$'`.
- `UNIQUE (special_item_id, restaurant_id, effective_from)`.

Indexes:

- `(restaurant_id, is_available, effective_from DESC)`.
- `(special_item_id, restaurant_id, effective_from DESC)`.

### 3.26 `gallery_images`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `restaurant_id` | `UUID` | Yes | FK → `restaurants.id` | `NULL` = shared brand image. |
| `image_url` | `TEXT` | No | | Object-storage HTTPS URL. |
| `alt_text` | `TEXT` | Yes | | Default/English alt text; translations preferred. |
| `category_code` | `VARCHAR(32)` | No | | `room`, `kitchen`, `dish`, `brand`, `event`, `other`. |
| `sort_order` | `INTEGER` | No | | Lower first within category. |
| `is_published` | `BOOLEAN` | No | | Default `false`. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `image_url ~ '^https://'`.
- `char_length(image_url) <= 2048`.
- `category_code IN ('room', 'kitchen', 'dish', 'brand', 'event', 'other')`.
- `sort_order >= 0`.
- `alt_text IS NULL OR char_length(trim(alt_text)) <= 300`.
- `deleted_at IS NULL OR is_published = false`.

Indexes:

- `(restaurant_id, category_code, sort_order)` partial where `is_published = true AND deleted_at IS NULL`.
- `(category_code, is_published, sort_order)`.
- Partial index on `restaurant_id` where `restaurant_id IS NULL`.

### 3.27 `gallery_image_translations` (supporting table)

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `gallery_image_id` | `UUID` | No | PK, FK → `gallery_images.id` | |
| `language_code` | `VARCHAR(10)` | No | PK, FK → `languages.language_code` | |
| `alt_text` | `TEXT` | No | | Localized alt text. |
| `caption` | `TEXT` | Yes | | Localized caption. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |

Constraints:

- Composite primary key `(gallery_image_id, language_code)`.
- `char_length(trim(alt_text)) BETWEEN 1 AND 300`.
- `caption IS NULL OR char_length(trim(caption)) <= 500`.

### 3.28 `social_links`

| Column | Type | Null | Key | Notes |
|---|---|---:|---|---|
| `id` | `UUID` | No | PK | |
| `restaurant_id` | `UUID` | No | FK → `restaurants.id` | Branch scope. |
| `platform` | `VARCHAR(32)` | No | | Approved platform code. |
| `url` | `TEXT` | No | | HTTPS URL. |
| `is_active` | `BOOLEAN` | No | | Default `true`. |
| `sort_order` | `INTEGER` | No | | Lower first. |
| `created_at` | `TIMESTAMPTZ` | No | | |
| `updated_at` | `TIMESTAMPTZ` | No | | |
| `deleted_at` | `TIMESTAMPTZ` | Yes | | Soft deletion. |

Constraints:

- `platform IN ('wechat', 'whatsapp', 'instagram', 'facebook', 'google_reviews', 'xiaohongshu', 'other')`.
- `url ~ '^https://'`.
- `char_length(url) <= 2048`.
- `sort_order >= 0`.
- `UNIQUE (restaurant_id, platform)`.
- `deleted_at IS NULL OR is_active = false`.
- `other` requires an internal label in a future `platform_label` field if multiple `other` links are ever needed.

Indexes:

- Partial unique on `(restaurant_id, platform)` where `deleted_at IS NULL`.
- `(restaurant_id, is_active, sort_order)`.

---

## 4. Field names and data types summary

| Concept | Postgres type | Rule |
|---|---|---|
| Primary keys | `UUID` | Generated with `gen_random_uuid()`. |
| Absolute timestamps | `TIMESTAMPTZ` | Stored UTC; rendered in branch timezone by application. |
| Reservation dates | `DATE` | Branch-local calendar date. |
| Reservation times | `TIME WITHOUT TIME ZONE` | Branch-local wall-clock time. |
| Opening times | `TIME WITHOUT TIME ZONE` | Branch-local; overnight flag supported. |
| Prices | `NUMERIC(10,2)` | Never `REAL`/`DOUBLE PRECISION`. |
| Currency | `CHAR(3)` | FK to `currencies`; CNY/SGD only in Phase 3.3. |
| Language | `VARCHAR(10)` | FK to `languages`; `en`/`zh-Hans` only in Phase 3.3. |
| Country/region | `CHAR(2)` | `CN`/`SG`; enforced on branch and PII tables. |
| Hashes | `CHAR(64)` | Hex-encoded SHA-256/HMAC for session tokens. |
| Password hash | `VARCHAR(255)` | Argon2id encoded hash only. |
| Object URLs | `TEXT` with HTTPS regex | No image bytes in PostgreSQL. |
| Audit payloads | `JSONB` | Redacted snapshots only. |

---

## 5. Primary keys and foreign keys

### Primary keys

- Surrogate `UUID id` for all business entities.
- Composite natural keys for translation and role-permission tables.
- Lookup tables keyed by stable code (`currency_code`, `language_code`, `role_code`, `permission_code`).

### Foreign keys

| Child | Parent | Policy |
|---|---|---|
| `restaurant_opening_hours.restaurant_id` | `restaurants.id` | Cascade on physical purge; soft delete parent normally. |
| `restaurants.currency_code` | `currencies.currency_code` | Restrict. |
| `admin_users.role_code` | `admin_roles.role_code` | Restrict. |
| `admin_role_permissions.role_code` | `admin_roles.role_code` | Cascade on physical purge. |
| `admin_role_permissions.permission_code` | `admin_permissions.permission_code` | Cascade on physical purge. |
| `admin_sessions.admin_user_id` | `admin_users.id` | Restrict. |
| `admin_audit_logs.admin_user_id` | `admin_users.id` | Set null on physical purge; normally retained. |
| `admin_audit_logs.restaurant_id` | `restaurants.id` | Restrict. |
| `enquiries.restaurant_id` | `restaurants.id` | Restrict. |
| `enquiries (restaurant_id, data_region_code)` | `restaurants (id, country_code)` | Restrict; region consistency. |
| `enquiries.language_code` | `languages.language_code` | Restrict. |
| `feedback.restaurant_id` | `restaurants.id` | Restrict. |
| `feedback (restaurant_id, data_region_code)` | `restaurants (id, country_code)` | Restrict; region consistency. |
| `feedback.language_code` | `languages.language_code` | Restrict. |
| `menu_categories` translations | `menu_categories.id` | Cascade on physical purge. |
| `menu_items.category_id` | `menu_categories.id` | Restrict. |
| `menu_items` translations | `menu_items.id` | Cascade on physical purge. |
| `menu_prices.menu_item_id` | `menu_items.id` | Restrict. |
| `menu_prices.restaurant_id` | `restaurants.id` | Restrict. |
| `menu_prices (restaurant_id, currency_code)` | `restaurants (id, currency_code)` | Restrict; currency consistency. |
| `menu_item_availability.menu_item_id` | `menu_items.id` | Restrict. |
| `menu_item_availability.restaurant_id` | `restaurants.id` | Restrict. |
| `special_collection_translations.collection_id` | `special_collections.id` | Cascade on physical purge. |
| `special_items.collection_id` | `special_collections.id` | Restrict. |
| `special_item_translations.special_item_id` | `special_items.id` | Cascade on physical purge. |
| `special_item_prices` FKs | `special_items`, `restaurants`, `restaurants(id,currency_code)` | Restrict / composite currency consistency. |
| `special_item_availability` FKs | `special_items`, `restaurants` | Restrict. |
| `gallery_images.restaurant_id` | `restaurants.id` | Restrict; `NULL` allowed for brand images. |
| `gallery_image_translations.gallery_image_id` | `gallery_images.id` | Cascade on physical purge. |
| `social_links.restaurant_id` | `restaurants.id` | Restrict. |
| All `language_code` FKs | `languages.language_code` | Restrict. |
| All `currency_code` FKs | `currencies.currency_code` | Restrict. |

---

## 6. Unique and check constraints

### Unique constraints

- `restaurants.branch_code`, `(restaurants.id, restaurants.country_code)`, `(restaurants.id, restaurants.currency_code)`.
- `admin_users.username`, `admin_users.email` case-insensitive and scoped to active users.
- `admin_sessions.session_token_hash`.
- `admin_password_reset_tokens.token_hash`.
- `enquiries` has no global uniqueness; `dedupe_key` is indexed for review, not constrained unique, because legitimate repeat enquiries are possible.
- `menu_categories.category_code` and `menu_items.item_code` case-insensitive while not deleted.
- `(entity_id, language_code, lower(name/title))` for translation tables.
- `menu_prices (menu_item_id, restaurant_id, currency_code, effective_from)`.
- `menu_item_availability (menu_item_id, restaurant_id, effective_from)`.
- `special_collections.collection_code`, `special_items.item_code`.
- `special_item_prices (special_item_id, restaurant_id, currency_code, effective_from)`.
- `special_item_availability (special_item_id, restaurant_id, effective_from)`.
- `social_links (restaurant_id, platform)`.

### Check constraint inventory

- Codes follow lowercase slug patterns.
- Country is exactly `CN` or `SG`.
- Timezone matches country: `Asia/Shanghai` for CN, `Asia/Singapore` for SG.
- Currency matches country: `CNY` for CN, `SGD` for SG.
- Prices are positive and services use `NUMERIC(10,2)`.
- Date ranges are ordered.
- Ratings are 1..5.
- Party size is 1..20 when supplied.
- Message lengths are bounded.
- URLs use HTTPS.
- Password hashes must be Argon2id-encoded; no plaintext column exists.
- Session-token hashes are lowercase hex; expiry is after creation.
- `admin_password_reset_tokens` stores only lowercase SHA-256 token hashes; tokens expire and are single-use through `used_at`/`revoked_at`.
- Publication/active/deleted flags are mutually consistent for soft-deletable content.
- Preferred date and time are both present or both absent.
- Special item price and currency are both present or both absent.

### Constraints intentionally not database-only

- Future-dated enquiries and visit dates: `CURRENT_DATE` is not immutable, so enforce in the write path or a trigger.
- Duplicate enquiry window: application-defined (for example, same branch, contact and preferred slot within N minutes) because legitimate duplicates must remain possible.
- Overlapping price/availability/hours periods: optional GiST exclusion constraints are recommended; if `btree_gist` is not approved, enforce in the write path plus a scheduled integrity check.
- Publication approval rules involving admin response content: application workflow.

---

## 7. Index recommendations

| Table | Index | Purpose |
|---|---|---|
| `restaurants` | unique `lower(branch_code)` where not deleted | Stable code lookup. |
| `restaurants` | `(country_code, city, is_active)` | Branch discovery by region. |
| `restaurant_opening_hours` | `(restaurant_id, day_of_week, valid_from DESC)` | Daily hours lookup. |
| `admin_users` | unique `lower(username)`, unique `lower(email)` | Login lookup. |
| `admin_sessions` | unique `session_token_hash` | Session validation. |
| `admin_sessions` | partial `expires_at` where not revoked | Expiry sweeps. |
| `admin_audit_logs` | `(created_at DESC)` | Timeline queries. |
| `admin_audit_logs` | `(entity_type, entity_id, created_at DESC)` | Entity history. |
| `enquiries` | `(restaurant_id, status, created_at DESC)` | Admin queue. |
| `enquiries` | `(restaurant_id, preferred_date, preferred_time)` | Date-based review. |
| `enquiries` | `(dedupe_key, restaurant_id, created_at DESC)` | Duplicate detection. |
| `feedback` | `(restaurant_id, publication_status, created_at DESC)` | Moderation queue. |
| `feedback` | `(restaurant_id, rating, created_at DESC)` | Rating reports. |
| `menu_items` | `(category_id, sort_order)` where not deleted | Public menu ordering. |
| `menu_prices` | `(restaurant_id, currency_code, is_active, effective_from DESC)` | Current branch price lookup. |
| `menu_item_availability` | `(restaurant_id, is_available, effective_from DESC)` | Current availability lookup. |
| `special_items` | `(collection_id, sort_order)` where not deleted | Specials ordering. |
| `special_item_prices` | `(restaurant_id, currency_code, is_active, effective_from DESC)` | Current special price lookup. |
| `gallery_images` | `(restaurant_id, category_code, sort_order)` where published | Public gallery ordering. |
| `social_links` | `(restaurant_id, is_active, sort_order)` | Branch link rendering. |
| All PII tables | `(data_region_code, created_at DESC)` | Regional retention jobs. |

Expression indexes using `lower(...)` should be created where unique constraints use case-insensitive matching. Full-text indexes are deferred until search requirements are confirmed.

---

## 8. Relationship cardinalities

See section 2 for the full cardinality matrix. Key rules:

- Every operational child row belongs to exactly one `restaurant`.
- `gallery_images.restaurant_id` is the only nullable branch FK; `NULL` means shared brand asset.
- Translation rows are one-per-language per content row; there are no nullable translation columns.
- Price/availability rows are historical/effective-dated; multiple rows per item/branch are expected.
- Admin sessions belong to one admin; permissions belong to many roles and roles to many permissions.
- Enquiries and feedback never imply confirmed bookings or inventory.

---

## 9. Bilingual content strategy

### Canonical language codes

| Code | Meaning | Frontend mapping |
|---|---|---|
| `en` | English | UI default `lang="en"`, toggle choice `en`. |
| `zh-Hans` | Simplified Chinese | HTML `lang="zh-Hans"`, toggle choice `zh`. |

The frontend uses static `data-zh`/`data-zh-html` attributes and `localStorage` (`js/site.js:75-107`). The database uses normalized translation rows instead. The API should map `?lang=zh` to `zh-Hans` when reading from the frontend, but store only `zh-Hans`.

### Translated entities

- `menu_category_translations`: category name and optional description.
- `menu_item_translations`: item name and description.
- `special_collection_translations`: collection title and description.
- `special_item_translations`: special item name and description.
- `gallery_image_translations`: alt text and optional caption.

### Content rules

- At least one translation is required for every active content row; `en` and `zh-Hans` are expected for Phase 3.3.
- Missing `zh-Hans` rows should be reported by an integrity check, not silently defaulted in the database.
- Bilingual source content already exists for 48 dishes and 6 Ube special items; Christmas has only poster text and needs a confirmed title/description before translation rows are seeded.
- Some existing descriptions explicitly say details are unclear (for example `menu.html:547`, `menu.html:562`, `specials.html:201`). The schema permits nullable descriptions and notes; unresolved provenance must not be invented.

---

## 10. Branch and currency strategy

### Branch model

- `restaurants` is the canonical branch registry.
- Two branches are expected: mainland China and Singapore. Exact branch codes, names, addresses, contacts and hours are not yet supplied; `visit.html:84-133` marks them as TBD.
- `restaurant_opening_hours` supports multiple periods, closed days, seasonal validity and overnight closing.

### Currency model

| Branch country | Currency | Timezone | Region code |
|---|---|---|---|
| `CN` | `CNY` | `Asia/Shanghai` | `CN` |
| `SG` | `SGD` | `Asia/Singapore` | `SG` |

These pairings are enforced by checks on `restaurants` and by composite FKs on price and personal-data tables. No exchange-rate conversion is stored; branch prices are stored directly in branch currency.

### Availability and pricing

- `menu_prices` and `special_item_prices` are branch-specific and effective-dated.
- `menu_item_availability` and `special_item_availability` are branch-specific and effective-dated.
- A missing price row means "not priced for that branch" and must not be displayed or inferred from another branch.
- A missing availability row inherits only the brand lifecycle status; it does not grant a price.
- The current frontend has no prices, so all price fields remain nullable only for `special_items.default_price`; `menu_prices.price` is non-nullable because a price row only exists when a price is known.

### Regional data separation

- `enquiries.data_region_code` and `feedback.data_region_code` must match the branch country through composite FKs.
- The existing Neon database is in `aws-ap-southeast-1`. Storing mainland China customer personal data in that region may require a cross-border transfer and compliance review; schema-level region tags do **not** grant legal permission.
- If compliance requires physical separation, deploy separate databases/schemas by `data_region_code` and keep this logical schema identical in each region.
- Do not assume Singapore hosting is acceptable for mainland China personal information.

---

## 11. Security considerations

### Authentication and authorization

- `admin_users.password_hash` stores Argon2id encoded hashes only; no plaintext password column exists.
- `admin_sessions` stores only a hash of the session token; the raw token is returned to the client and never persisted.
- Sessions have `expires_at` and `revoked_at`; inactive sessions are excluded by application queries.
- RBAC is modelled through `admin_roles`, `admin_permissions` and `admin_role_permissions`.
- `failed_login_count` and `locked_until` support brute-force throttling.
- Role/permission seed values are unresolved and require owner approval.

### Auditability

- `admin_audit_logs` is append-only and records action, actor, scope, entity and redacted before/after state.
- Audit payloads must never contain passwords, session tokens, raw personal-data exports or payment card data.
- Status changes to enquiries and publication changes to feedback should always produce audit rows.

### Data protection

- No payment card information is stored.
- No uploaded image bytes are stored in PostgreSQL; only HTTPS object-storage URLs.
- Public contact email/phone fields are separated from admin credentials.
- Feedback and enquiry messages may contain personal data and must be access-controlled.
- Use least-privilege database roles for API, migrations and reporting.
- Enable TLS, Neon IP/private-link controls where available, and secret rotation through environment configuration rather than database rows.
- Consider row-level security by `restaurant_id` and `data_region_code` if multi-region administrator access is introduced.

---

## 12. Data retention considerations

| Data | Suggested retention | Action |
|---|---:|---|
| `admin_sessions` | 30 days after expiry/revocation | Physical purge by retention job. |
| `admin_password_reset_tokens` | 30 days after expiry/use/revocation | Physical purge by retention job. |
| `enquiries` | 24 months after `updated_at`, or shorter if policy requires | Anonymize contact/message fields, then delete. |
| `feedback` | Until explicitly archived; review after 36 months | Anonymize optional customer name; keep rating/aggregate. |
| `admin_audit_logs` | 24 months minimum, longer if required by policy | Archive to approved storage, then purge. |
| `admin_users` | Account lifetime plus audit period | Deactivate; do not hard delete while audit rows reference it. |
| Content tables | Indefinite while active | Soft delete via `deleted_at`; physical purge only after review. |
| Price/availability history | 7 years or business-policy period | Retain for audit of displayed prices. |
| Gallery/social images | Indefinite while published | Soft delete; object storage lifecycle handles files. |

Retention jobs must be region-aware. Mainland China and Singapore customer data should not be mechanically copied between regions. Exact periods and lawful bases require owner/legal confirmation.

## Phase 4.7 security addition — `admin_rate_limit_counters`

The proposed Phase 4.7 migration adds `admin_rate_limit_counters` for shared,
durable abuse controls on administrator login, password-reset requests, and
password-reset attempts. The table stores only a namespaced SHA-256 digest of
the bucket key; raw IP addresses, email addresses, and reset tokens are never
stored.

| Column | Type | Purpose |
|---|---|---|
| `key_hash` | `CHAR(64)` primary key | Hashed IP/account/token bucket key |
| `counter` | `INTEGER` | Atomic request count in the active window |
| `window_started_at` | `TIMESTAMPTZ` | Beginning of the current counter window |
| `expires_at` | `TIMESTAMPTZ` | Safe expiration boundary for the bucket |

The migration adds non-negative/exact-hash/valid-expiration checks and an
expiration index. Counters are incremented with PostgreSQL upsert operations so
concurrent requests cannot bypass the threshold. The migration is generated
but remains unapplied until explicitly approved.

## Phase 4.8 security addition — `admin_user_restaurant_scopes`

Branch-scoped administration requires an explicit assignment table because the
existing `admin_users` table stores a role but no restaurant scope. The
generated migration adds `admin_user_restaurant_scopes` with a composite primary
key of `admin_user_id` and `restaurant_id`, active-state tracking, timestamps,
and foreign keys to `admin_users` and `restaurants`. Management queries fail
closed when an administrator has no active assignment for a branch. No scope
assignments are seeded by this phase.

---

## 13. Future scalability considerations

- **Partitioning:** `enquiries`, `feedback` and `admin_audit_logs` can be partitioned by `created_at` month and sub-partitioned by `data_region_code` if volumes grow.
- **Regional sharding:** If compliance requires, deploy independent regional databases with identical logical schemas and route by `data_region_code`.
- **Price history:** Effective-dated price rows support future time-of-day pricing, promotions and approval workflows without schema breaks.
- **Translations:** Adding a language requires one lookup row plus translation rows; no schema change.
- **Search:** Add `tsvector` generated columns and GIN indexes when bilingual search is requested; do not add them speculatively.
- **Media:** Object storage plus CDN remains the source of truth; consider image variant metadata later.
- **Enquiry workflow:** If the business later approves a real booking engine, add table inventory, holds and confirmations as new tables; do not repurpose `enquiries`.
- **RBAC:** Permission codes allow fine-grained roles without adding columns to `admin_users`.
- **Observability:** Index audit/event timestamps for reporting; consider append-only archives outside the primary database.
- **Constraints:** Optional GiST exclusion constraints improve integrity if the `btree_gist` extension is approved.

---

## 14. Missing business decisions

These must be resolved before seeding data or implementing Phase 3.4 models:

1. Confirmed branch names, codes, countries, cities, addresses, phone numbers, WhatsApp numbers, emails, maps URLs and active status.
2. Exact timezone/currency pairing confirmation; this design assumes CN→CNY/Asia/Shanghai and SG→SGD/Asia/Singapore.
3. Whether the mainland branch is physically one site or multiple service locations.
4. Stable codes for all 8 categories and 48 menu items; current frontend IDs are DOM IDs and should be reviewed before becoming `item_code` values.
5. All menu prices and currency per branch; none are supplied in the frontend.
6. Christmas collection code, title, description, dates and item list; current source is poster-only.
7. Ube collection code, dates, prices and branch availability; 6 item names/images exist but no price or dates.
8. Gallery category taxonomy and whether room images are brand-wide or branch-specific.
9. Instagram, WeChat, WhatsApp, Facebook, Google Reviews and other approved account URLs/handles.
10. Google Maps and Google review links.
11. Enquiry contact-method defaults; the current prototype has no explicit contact-method field.
12. Enquiry status ownership and notification rules; `confirmed` must remain a manual workflow status for now.
13. Feedback publication approval rules and whether customer names may be displayed publicly.
14. Consent/privacy notices and retention periods for CN and SG personal data.
15. Whether mainland China personal data may be stored in `aws-ap-southeast-1`; obtain compliance/legal review.
16. Role names and permission matrix for administrators.
17. Object-storage bucket, CDN domain and URL conventions.
18. Production public domain; frontend metadata currently references `https://little-nonya.apps.grok.bot/...` and needs confirmation.
19. Whether historical city mentions in `story.html` correspond to any current operational branches; they are narrative only.

---

## 15. Historical Phase 3.3 status

The preceding Phase 3.3 design work was documentation-only. Subsequent phases
implemented the ORM and generated migrations, while production application of
new migrations remains separately approval-gated. No role, permission,
administrator, restaurant, or scope seed data is included in this document.
