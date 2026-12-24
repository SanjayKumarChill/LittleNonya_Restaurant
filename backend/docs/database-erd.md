# Little Nonya Database ER Diagram

## Phase 3.3 — Design-only entity relationship diagram

This Mermaid diagram shows the major entities and relationships defined in `backend/docs/database-schema.md`. It is documentation only and does not create tables.

```mermaid
erDiagram
    CURRENCIES ||--o{ RESTAURANTS : uses
    CURRENCIES ||--o{ MENU_PRICES : denominates
    CURRENCIES ||--o{ SPECIAL_ITEMS : default_for
    CURRENCIES ||--o{ SPECIAL_ITEM_PRICES : denominates

    LANGUAGES ||--o{ MENU_CATEGORY_TRANSLATIONS : translates
    LANGUAGES ||--o{ MENU_ITEM_TRANSLATIONS : translates
    LANGUAGES ||--o{ SPECIAL_COLLECTION_TRANSLATIONS : translates
    LANGUAGES ||--o{ SPECIAL_ITEM_TRANSLATIONS : translates
    LANGUAGES ||--o{ GALLERY_IMAGE_TRANSLATIONS : translates
    LANGUAGES ||--o{ ENQUIRIES : customer_language
    LANGUAGES ||--o{ FEEDBACK : customer_language

    RESTAURANTS ||--o{ RESTAURANT_OPENING_HOURS : has
    RESTAURANTS ||--o{ ENQUIRIES : receives
    RESTAURANTS ||--o{ FEEDBACK : receives
    RESTAURANTS ||--o{ MENU_PRICES : sets
    RESTAURANTS ||--o{ MENU_ITEM_AVAILABILITY : controls
    RESTAURANTS ||--o{ SPECIAL_ITEM_PRICES : sets
    RESTAURANTS ||--o{ SPECIAL_ITEM_AVAILABILITY : controls
    RESTAURANTS ||--o{ SOCIAL_LINKS : publishes
    RESTAURANTS ||--o{ ADMIN_AUDIT_LOGS : scopes
    GALLERY_IMAGES }o--o| RESTAURANTS : optional_branch

    MENU_CATEGORIES ||--o{ MENU_CATEGORY_TRANSLATIONS : has
    MENU_CATEGORIES ||--o{ MENU_ITEMS : contains
    MENU_ITEMS ||--o{ MENU_ITEM_TRANSLATIONS : has
    MENU_ITEMS ||--o{ MENU_PRICES : priced_by
    MENU_ITEMS ||--o{ MENU_ITEM_AVAILABILITY : available_at

    SPECIAL_COLLECTIONS ||--o{ SPECIAL_COLLECTION_TRANSLATIONS : has
    SPECIAL_COLLECTIONS ||--o{ SPECIAL_ITEMS : contains
    SPECIAL_ITEMS ||--o{ SPECIAL_ITEM_TRANSLATIONS : has
    SPECIAL_ITEMS ||--o{ SPECIAL_ITEM_PRICES : priced_by
    SPECIAL_ITEMS ||--o{ SPECIAL_ITEM_AVAILABILITY : available_at

    GALLERY_IMAGES ||--o{ GALLERY_IMAGE_TRANSLATIONS : has

    ADMIN_ROLES ||--o{ ADMIN_USERS : assigned_to
    ADMIN_ROLES ||--o{ ADMIN_ROLE_PERMISSIONS : grants
    ADMIN_PERMISSIONS ||--o{ ADMIN_ROLE_PERMISSIONS : included_in
    ADMIN_USERS ||--o{ ADMIN_SESSIONS : has
    ADMIN_USERS ||--o{ ADMIN_PASSWORD_RESET_TOKENS : requests
    ADMIN_USERS ||--o{ ADMIN_AUDIT_LOGS : performs

    CURRENCIES {
        char currency_code PK
        varchar currency_name
        smallint minor_unit_digits
        boolean is_active
    }

    LANGUAGES {
        varchar language_code PK
        varchar display_name
        boolean is_active
    }

    RESTAURANTS {
        uuid id PK
        varchar branch_name
        varchar branch_code UK
        char country_code
        varchar city
        text address
        varchar phone
        varchar whatsapp
        varchar email
        char currency_code FK
        varchar timezone_name
        text google_maps_url
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    RESTAURANT_OPENING_HOURS {
        uuid id PK
        uuid restaurant_id FK
        smallint day_of_week
        time opens_at
        time closes_at
        boolean closes_next_day
        boolean is_closed
        date valid_from
        date valid_until
        timestamptz created_at
        timestamptz updated_at
    }

    ADMIN_ROLES {
        varchar role_code PK
        varchar role_name
        text description
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    ADMIN_PERMISSIONS {
        varchar permission_code PK
        text description
        boolean is_active
    }

    ADMIN_ROLE_PERMISSIONS {
        varchar role_code PK
        varchar permission_code PK
    }

    ADMIN_USERS {
        uuid id PK
        varchar username
        varchar email
        varchar password_hash
        varchar role_code FK
        boolean is_active
        timestamptz last_login_at
        integer failed_login_count
        timestamptz locked_until
        timestamptz created_at
        timestamptz updated_at
    }

    ADMIN_SESSIONS {
        uuid id PK
        uuid admin_user_id FK
        char session_token_hash UK
        timestamptz expires_at
        timestamptz created_at
        timestamptz revoked_at
    }

    ADMIN_PASSWORD_RESET_TOKENS {
        uuid id PK
        uuid admin_user_id FK
        char token_hash UK
        timestamptz expires_at
        timestamptz created_at
        timestamptz used_at
        timestamptz revoked_at
    }

    ADMIN_AUDIT_LOGS {
        uuid id PK
        uuid admin_user_id FK
        uuid restaurant_id FK
        varchar action_code
        varchar entity_type
        uuid entity_id
        jsonb before_json
        jsonb after_json
        inet ip_address
        text user_agent
        timestamptz created_at
    }

    ENQUIRIES {
        uuid id PK
        uuid restaurant_id FK
        char data_region_code
        varchar customer_name
        varchar email
        varchar phone
        date preferred_date
        time preferred_time
        smallint party_size
        text customer_message
        varchar preferred_contact_method
        varchar language_code FK
        varchar status
        text admin_notes
        char dedupe_key
        timestamptz created_at
        timestamptz updated_at
    }

    FEEDBACK {
        uuid id PK
        uuid restaurant_id FK
        char data_region_code
        varchar customer_name
        smallint rating
        text feedback_message
        date visit_date
        varchar language_code FK
        varchar publication_status
        text admin_response
        timestamptz created_at
        timestamptz updated_at
    }

    MENU_CATEGORIES {
        uuid id PK
        varchar category_code UK
        integer sort_order
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    MENU_CATEGORY_TRANSLATIONS {
        uuid category_id PK
        varchar language_code PK
        varchar name
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    MENU_ITEMS {
        uuid id PK
        varchar item_code UK
        uuid category_id FK
        text image_url
        varchar availability_status
        integer sort_order
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    MENU_ITEM_TRANSLATIONS {
        uuid item_id PK
        varchar language_code PK
        varchar name
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    MENU_PRICES {
        uuid id PK
        uuid menu_item_id FK
        uuid restaurant_id FK
        char currency_code FK
        numeric price
        date effective_from
        date effective_until
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    MENU_ITEM_AVAILABILITY {
        uuid id PK
        uuid menu_item_id FK
        uuid restaurant_id FK
        boolean is_available
        varchar reason_code
        date effective_from
        date effective_until
        timestamptz created_at
        timestamptz updated_at
    }

    SPECIAL_COLLECTIONS {
        uuid id PK
        varchar collection_code UK
        date start_date
        date end_date
        boolean is_active
        integer sort_order
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    SPECIAL_COLLECTION_TRANSLATIONS {
        uuid collection_id PK
        varchar language_code PK
        varchar title
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    SPECIAL_ITEMS {
        uuid id PK
        uuid collection_id FK
        varchar item_code UK
        text image_url
        numeric default_price
        char default_currency_code FK
        varchar availability_status
        integer sort_order
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    SPECIAL_ITEM_TRANSLATIONS {
        uuid special_item_id PK
        varchar language_code PK
        varchar name
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    SPECIAL_ITEM_PRICES {
        uuid id PK
        uuid special_item_id FK
        uuid restaurant_id FK
        char currency_code FK
        numeric price
        date effective_from
        date effective_until
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    SPECIAL_ITEM_AVAILABILITY {
        uuid id PK
        uuid special_item_id FK
        uuid restaurant_id FK
        boolean is_available
        varchar reason_code
        date effective_from
        date effective_until
        timestamptz created_at
        timestamptz updated_at
    }

    GALLERY_IMAGES {
        uuid id PK
        uuid restaurant_id FK
        text image_url
        text alt_text
        varchar category_code
        integer sort_order
        boolean is_published
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }

    GALLERY_IMAGE_TRANSLATIONS {
        uuid gallery_image_id PK
        varchar language_code PK
        text alt_text
        text caption
        timestamptz created_at
        timestamptz updated_at
    }

    SOCIAL_LINKS {
        uuid id PK
        uuid restaurant_id FK
        varchar platform
        text url
        boolean is_active
        integer sort_order
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }
```

## Entity purpose table

| Entity | Purpose |
|---|---|
| `currencies` | Lookup for allowed ISO currency codes; CNY and SGD for Phase 3.3. |
| `languages` | Lookup for allowed content languages; `en` and `zh-Hans` for Phase 3.3. |
| `restaurants` | Canonical branch registry with contact, location, currency and timezone data. |
| `restaurant_opening_hours` | Multiple opening periods, closed days and seasonal rules per branch. |
| `admin_roles` | Named RBAC roles for administrator access. |
| `admin_permissions` | Fine-grained permission codes available to roles. |
| `admin_role_permissions` | Join table mapping roles to permissions. |
| `admin_users` | Administrator accounts with Argon2id password hashes and role assignment. |
| `admin_sessions` | Server-side sessions storing only hashed session tokens and expiry/revocation state. |
| `admin_password_reset_tokens` | Short-lived, single-use administrator reset credentials storing only token hashes. |
| `admin_audit_logs` | Append-only record of administrative actions with redacted before/after state. |
| `enquiries` | Reservation and general enquiries; not a booking/inventory engine. |
| `feedback` | Customer feedback with rating, moderation status and optional response. |
| `menu_categories` | Canonical brand-level menu categories used for ordering and filtering. |
| `menu_category_translations` | English and Simplified Chinese category names/descriptions. |
| `menu_items` | Canonical menu items with code, category, image, status and ordering. |
| `menu_item_translations` | English and Simplified Chinese item names/descriptions. |
| `menu_prices` | Effective-dated branch-specific menu prices in branch currency. |
| `menu_item_availability` | Effective-dated branch-specific availability for menu items. |
| `special_collections` | Seasonal collections such as Christmas and the Ube/Nyonya collection. |
| `special_collection_translations` | Bilingual collection titles and descriptions. |
| `special_items` | Items belonging to a special collection, with optional reference price. |
| `special_item_translations` | Bilingual special item names and descriptions. |
| `special_item_prices` | Effective-dated branch-specific prices that override reference prices. |
| `special_item_availability` | Effective-dated branch-specific availability for special items. |
| `gallery_images` | Managed gallery assets with optional branch scope and publication state. |
| `gallery_image_translations` | Bilingual alt text and captions for gallery images. |
| `social_links` | Branch-specific social, WhatsApp and review links. |

## Relationship integrity checklist

- Every `restaurant_id` FK points to `restaurants.id`, except where a composite FK also carries the region or currency.
- Every `language_code` FK points to `languages.language_code`.
- Every `currency_code` FK points to `currencies.currency_code`.
- `enquiries` and `feedback` carry `data_region_code` constrained to match the owning branch country.
- `menu_prices`, `special_item_prices` and restaurant currency fields use the same currency rules.
- Translation rows are keyed by parent entity plus `language_code`.
- `gallery_images.restaurant_id` is intentionally nullable for shared brand imagery.
- No relationship implies automatic booking confirmation, table inventory or payment processing.
