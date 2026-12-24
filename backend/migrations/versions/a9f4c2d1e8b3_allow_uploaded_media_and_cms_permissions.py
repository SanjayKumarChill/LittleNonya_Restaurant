"""allow uploaded media URLs and add inline CMS permissions

Revision ID: a9f4c2d1e8b3
Revises: 81c2a7e4f9d1
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a9f4c2d1e8b3"
down_revision: Union[str, Sequence[str], None] = "81c2a7e4f9d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_URL_EXPR = (
    "(image_url ~ '^https://' "
    "OR image_url ~ '^/api/v1/uploads/[0-9a-f-]{36}\\.(jpg|png|webp|gif)$' "
    "OR image_url ~ '^images/[a-zA-Z0-9._/-]+\\.(jpg|jpeg|png|webp|gif)$')"
)

NEW_PERMISSIONS = [
    ("gallery.manage", "Manage gallery images and captions"),
    ("inbox.manage", "Read and respond to branch enquiries and feedback"),
    ("site.content.manage", "Manage inline website copy overrides"),
]


def upgrade() -> None:
    op.execute(sa.text("ALTER TABLE menu_items DROP CONSTRAINT IF EXISTS ck_menu_items_image_url_https"))
    op.execute(
        sa.text(
            f"ALTER TABLE menu_items ADD CONSTRAINT ck_menu_items_image_url_https "
            f"CHECK (image_url IS NULL OR {NEW_URL_EXPR})"
        )
    )

    op.execute(sa.text("ALTER TABLE special_items DROP CONSTRAINT IF EXISTS ck_special_items_image_url_https"))
    op.execute(
        sa.text(
            f"ALTER TABLE special_items ADD CONSTRAINT ck_special_items_image_url_https "
            f"CHECK (image_url IS NULL OR {NEW_URL_EXPR})"
        )
    )

    op.execute(sa.text("ALTER TABLE gallery_images DROP CONSTRAINT IF EXISTS ck_gallery_images_image_url_https"))
    op.execute(
        sa.text(
            f"ALTER TABLE gallery_images ADD CONSTRAINT ck_gallery_images_image_url_https "
            f"CHECK ({NEW_URL_EXPR})"
        )
    )

    for code, desc in NEW_PERMISSIONS:
        op.execute(
            sa.text(
                "INSERT INTO admin_permissions (permission_code, description, is_active) "
                "VALUES (:code, :desc, true) "
                "ON CONFLICT (permission_code) DO NOTHING"
            ).bindparams(code=code, desc=desc)
        )
        op.execute(
            sa.text(
                "INSERT INTO admin_role_permissions (role_code, permission_code) "
                "SELECT 'owner', :code "
                "WHERE EXISTS (SELECT 1 FROM admin_roles WHERE role_code = 'owner') "
                "ON CONFLICT (role_code, permission_code) DO NOTHING"
            ).bindparams(code=code)
        )

    for lang_code, display_name in (("en", "English"), ("zh-Hans", "Simplified Chinese")):
        op.execute(
            sa.text(
                "INSERT INTO languages (language_code, display_name, is_active) "
                "VALUES (:code, :name, true) "
                "ON CONFLICT (language_code) DO NOTHING"
            ).bindparams(code=lang_code, name=display_name)
        )

    for curr_code, curr_name, minor in (("CNY", "Chinese Yuan", 2), ("SGD", "Singapore Dollar", 2)):
        op.execute(
            sa.text(
                "INSERT INTO currencies (currency_code, currency_name, minor_unit_digits, is_active) "
                "VALUES (:code, :name, :minor, true) "
                "ON CONFLICT (currency_code) DO NOTHING"
            ).bindparams(code=curr_code, name=curr_name, minor=minor)
        )


def downgrade() -> None:
    for code, _ in NEW_PERMISSIONS:
        op.execute(
            sa.text("DELETE FROM admin_role_permissions WHERE permission_code = :code").bindparams(code=code)
        )
        op.execute(
            sa.text("DELETE FROM admin_permissions WHERE permission_code = :code").bindparams(code=code)
        )

    op.execute(sa.text("ALTER TABLE gallery_images DROP CONSTRAINT IF EXISTS ck_gallery_images_image_url_https"))
    op.execute(
        sa.text(
            "ALTER TABLE gallery_images ADD CONSTRAINT ck_gallery_images_image_url_https "
            "CHECK (image_url ~ '^https://')"
        )
    )

    op.execute(sa.text("ALTER TABLE special_items DROP CONSTRAINT IF EXISTS ck_special_items_image_url_https"))
    op.execute(
        sa.text(
            "ALTER TABLE special_items ADD CONSTRAINT ck_special_items_image_url_https "
            "CHECK (image_url IS NULL OR image_url ~ '^https://')"
        )
    )

    op.execute(sa.text("ALTER TABLE menu_items DROP CONSTRAINT IF EXISTS ck_menu_items_image_url_https"))
    op.execute(
        sa.text(
            "ALTER TABLE menu_items ADD CONSTRAINT ck_menu_items_image_url_https "
            "CHECK (image_url IS NULL OR image_url ~ '^https://')"
        )
    )
