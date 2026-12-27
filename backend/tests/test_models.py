from __future__ import annotations

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlalchemy import DateTime, Numeric as SANumeric
from sqlalchemy.dialects.postgresql import CHAR, INET, JSONB, NUMERIC, UUID
from sqlalchemy.orm import configure_mappers

from app.models import (
    AdminAuditLog,
    AdminPasswordResetToken,
    AdminRateLimitCounter,
    AdminUserRestaurantScope,
    AdminPermission,
    AdminRole,
    AdminRolePermission,
    AdminSession,
    AdminUser,
    Base,
    Currency,
    Enquiry,
    Feedback,
    GalleryImage,
    GalleryImageTranslation,
    Language,
    MenuCategory,
    MenuCategoryTranslation,
    MenuItem,
    MenuItemAvailability,
    MenuItemTranslation,
    MenuPrice,
    Restaurant,
    RestaurantOpeningHours,
    SiteOverride,
    SiteSetting,
    SocialLink,
    SpecialCollection,
    SpecialCollectionTranslation,
    SpecialItem,
    SpecialItemAvailability,
    SpecialItemPrice,
    SpecialItemTranslation,
)

EXPECTED_TABLES = {
    "currencies",
    "languages",
    "restaurants",
    "restaurant_opening_hours",
    "admin_roles",
    "admin_permissions",
    "admin_role_permissions",
    "admin_users",
    "admin_sessions",
    "admin_audit_logs",
    "admin_password_reset_tokens",
    "admin_rate_limit_counters",
    "admin_user_restaurant_scopes",
    "enquiries",
    "feedback",
    "menu_categories",
    "menu_category_translations",
    "menu_items",
    "menu_item_translations",
    "menu_prices",
    "menu_item_availability",
    "special_collections",
    "special_collection_translations",
    "special_items",
    "special_item_translations",
    "special_item_prices",
    "special_item_availability",
    "gallery_images",
    "gallery_image_translations",
    "social_links",
    "site_overrides",
    "site_settings",
}

MODEL_BY_TABLE = {
    "currencies": Currency,
    "languages": Language,
    "restaurants": Restaurant,
    "restaurant_opening_hours": RestaurantOpeningHours,
    "admin_roles": AdminRole,
    "admin_permissions": AdminPermission,
    "admin_role_permissions": AdminRolePermission,
    "admin_users": AdminUser,
    "admin_sessions": AdminSession,
    "admin_audit_logs": AdminAuditLog,
    "admin_password_reset_tokens": AdminPasswordResetToken,
    "admin_rate_limit_counters": AdminRateLimitCounter,
    "admin_user_restaurant_scopes": AdminUserRestaurantScope,
    "enquiries": Enquiry,
    "feedback": Feedback,
    "menu_categories": MenuCategory,
    "menu_category_translations": MenuCategoryTranslation,
    "menu_items": MenuItem,
    "menu_item_translations": MenuItemTranslation,
    "menu_prices": MenuPrice,
    "menu_item_availability": MenuItemAvailability,
    "special_collections": SpecialCollection,
    "special_collection_translations": SpecialCollectionTranslation,
    "special_items": SpecialItem,
    "special_item_translations": SpecialItemTranslation,
    "special_item_prices": SpecialItemPrice,
    "special_item_availability": SpecialItemAvailability,
    "gallery_images": GalleryImage,
    "gallery_image_translations": GalleryImageTranslation,
    "social_links": SocialLink,
    "site_overrides": SiteOverride,
    "site_settings": SiteSetting,
}


def _uq_cols(table):
    return {tuple(c.name for c in cst.columns) for cst in table.constraints if isinstance(cst, UniqueConstraint)}


def _ck_names(table):
    return {cst.name for cst in table.constraints if isinstance(cst, CheckConstraint)}


def _index_names(table):
    return {idx.name for idx in table.indexes}


def test_all_models_registered_in_metadata() -> None:
    assert set(Base.metadata.tables) == EXPECTED_TABLES
    assert len(Base.metadata.tables) == 32
    assert set(MODEL_BY_TABLE) == EXPECTED_TABLES


def test_mapper_configuration_succeeds() -> None:
    configure_mappers()
    assert len(Base.registry.mappers) >= 32


def test_foreign_keys_reference_existing_tables_and_columns() -> None:
    for table_name, table in Base.metadata.tables.items():
        for fk in table.foreign_keys:
            assert fk.column.table.name in Base.metadata.tables, (table_name, fk)
            target = Base.metadata.tables[fk.column.table.name]
            assert fk.column.name in target.c, (table_name, fk)


def test_core_relationships_configured() -> None:
    assert Restaurant.opening_hours.property.mapper.class_ is RestaurantOpeningHours
    assert Restaurant.enquiries.property.mapper.class_ is Enquiry
    assert Restaurant.menu_prices.property.mapper.class_ is MenuPrice
    assert MenuCategory.items.property.mapper.class_ is MenuItem
    assert MenuItem.translations.property.mapper.class_ is MenuItemTranslation
    assert MenuItem.prices.property.mapper.class_ is MenuPrice
    assert SpecialCollection.items.property.mapper.class_ is SpecialItem
    assert SpecialItem.translations.property.mapper.class_ is SpecialItemTranslation
    assert GalleryImage.translations.property.mapper.class_ is GalleryImageTranslation
    assert AdminRole.users.property.mapper.class_ is AdminUser
    assert AdminUser.sessions.property.mapper.class_ is AdminSession
    assert AdminUser.password_reset_tokens.property.mapper.class_ is AdminPasswordResetToken
    assert AdminAuditLog.admin_user.property.mapper.class_ is AdminUser


def test_postgres_types_and_money_precision() -> None:
    assert isinstance(Restaurant.__table__.c.id.type, UUID)
    assert isinstance(Restaurant.__table__.c.created_at.type, DateTime)
    assert Restaurant.__table__.c.created_at.type.timezone is True
    assert isinstance(MenuPrice.__table__.c.price.type, SANumeric)
    assert MenuPrice.__table__.c.price.type.precision == 10
    assert MenuPrice.__table__.c.price.type.scale == 2
    assert isinstance(SpecialItem.__table__.c.default_price.type, SANumeric)
    assert isinstance(AdminSession.__table__.c.session_token_hash.type, CHAR)
    assert AdminSession.__table__.c.session_token_hash.type.length == 64
    assert isinstance(AdminAuditLog.__table__.c.before_json.type, JSONB)
    assert isinstance(AdminAuditLog.__table__.c.ip_address.type, INET)
    assert isinstance(AdminPasswordResetToken.__table__.c.id.type, UUID)
    assert isinstance(AdminPasswordResetToken.__table__.c.token_hash.type, CHAR)
    assert AdminPasswordResetToken.__table__.c.token_hash.type.length == 64


def test_key_unique_and_check_constraints_present() -> None:
    restaurants = Restaurant.__table__
    assert ("id", "country_code") in _uq_cols(restaurants)
    assert ("id", "currency_code") in _uq_cols(restaurants)
    assert "ck_restaurants_currency_matches_country" in _ck_names(restaurants)
    assert "ck_restaurants_timezone_matches_country" in _ck_names(restaurants)

    enquiries = Enquiry.__table__
    assert "ck_enquiries_status_allowed" in _ck_names(enquiries)
    assert "ck_enquiries_data_region_code_allowed" in _ck_names(enquiries)
    fks = {tuple(c.key for c in fk.columns): (fk.referred_table.name, tuple(c.name for c in fk.elements[0].column.table.primary_key.columns) if False else tuple(el.column.name for el in fk.elements)) for fk in enquiries.foreign_key_constraints}
    assert fks[("restaurant_id", "data_region_code")] == ("restaurants", ("id", "country_code"))

    feedback = Feedback.__table__
    assert "ck_feedback_rating_range" in _ck_names(feedback)
    assert "ck_feedback_publication_status_allowed" in _ck_names(feedback)

    menu_prices = MenuPrice.__table__
    assert ("menu_item_id", "restaurant_id", "currency_code", "effective_from") in _uq_cols(menu_prices)
    menu_price_fks = {tuple(c.key for c in fk.columns): (fk.referred_table.name, tuple(el.column.name for el in fk.elements)) for fk in menu_prices.foreign_key_constraints}
    assert menu_price_fks[("restaurant_id", "currency_code")] == ("restaurants", ("id", "currency_code"))

    special_items = SpecialItem.__table__
    assert "ck_special_items_default_price_currency_pair" in _ck_names(special_items)

    users = AdminUser.__table__
    assert "ck_admin_users_password_hash_argon2id" in _ck_names(users)
    assert "ix_admin_users_username_active_lower" in _index_names(users)
    assert "ix_admin_users_email_active_lower" in _index_names(users)

    sessions = AdminSession.__table__
    assert "ck_admin_sessions_session_token_hash_hex" in _ck_names(sessions)
    assert "ix_admin_sessions_session_token_hash" in _index_names(sessions)

    reset_tokens = AdminPasswordResetToken.__table__
    assert "ck_admin_password_reset_tokens_token_hash_hex" in _ck_names(reset_tokens)
    assert "ck_admin_password_reset_tokens_expires_after_created" in _ck_names(reset_tokens)
    assert "ck_admin_password_reset_tokens_used_after_created" in _ck_names(reset_tokens)
    assert "ck_admin_password_reset_tokens_revoked_after_created" in _ck_names(reset_tokens)
    assert "ix_admin_password_reset_tokens_token_hash" in _index_names(reset_tokens)
    assert "ix_admin_password_reset_tokens_admin_user_created_at" in _index_names(reset_tokens)
    assert "ix_admin_password_reset_tokens_admin_user_expires_at_active" in _index_names(reset_tokens)
    active_index = next(
        index for index in reset_tokens.indexes
        if index.name == "ix_admin_password_reset_tokens_admin_user_expires_at_active"
    )
    assert str(active_index.dialect_options["postgresql"]["where"]) == "used_at IS NULL AND revoked_at IS NULL"


def test_translation_tables_use_composite_keys() -> None:
    assert list(MenuCategoryTranslation.__table__.primary_key.columns.keys()) == ["category_id", "language_code"]
    assert list(MenuItemTranslation.__table__.primary_key.columns.keys()) == ["item_id", "language_code"]
    assert list(SpecialCollectionTranslation.__table__.primary_key.columns.keys()) == ["collection_id", "language_code"]
    assert list(SpecialItemTranslation.__table__.primary_key.columns.keys()) == ["special_item_id", "language_code"]
    assert list(GalleryImageTranslation.__table__.primary_key.columns.keys()) == ["gallery_image_id", "language_code"]


def test_branch_scope_and_soft_delete_columns() -> None:
    assert "restaurant_id" in MenuPrice.__table__.c
    assert "restaurant_id" in MenuItemAvailability.__table__.c
    assert "restaurant_id" in SpecialItemPrice.__table__.c
    assert "restaurant_id" in SpecialItemAvailability.__table__.c
    assert "restaurant_id" in SocialLink.__table__.c
    assert GalleryImage.__table__.c.restaurant_id.nullable is True
    for model in [Restaurant, MenuCategory, MenuItem, SpecialCollection, SpecialItem, GalleryImage, SocialLink]:
        assert "deleted_at" in model.__table__.c
