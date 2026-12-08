"""Add the M1 catalogue and initial product categories."""

from collections.abc import Sequence
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "manufacturers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column("website", sa.String(length=2048), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "product_categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("parent_id <> id", name="ck_category_not_own_parent"),
        sa.ForeignKeyConstraint(["parent_id"], ["product_categories.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(
        op.f("ix_product_categories_parent_id"), "product_categories", ["parent_id"], unique=False
    )
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("website", sa.String(length=2048), nullable=True),
        sa.Column("contact_name", sa.String(length=200), nullable=True),
        sa.Column("contact_email", sa.String(length=254), nullable=True),
        sa.Column("contact_phone", sa.String(length=50), nullable=True),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column("default_currency", sa.String(length=3), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "film_stocks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("manufacturer_id", sa.Uuid(), nullable=False),
        sa.Column("commercial_name", sa.String(length=200), nullable=False),
        sa.Column("nominal_iso", sa.Integer(), nullable=True),
        sa.Column(
            "film_type",
            sa.Enum(
                "monochrome_negative",
                "colour_negative",
                "colour_reversal",
                "monochrome_reversal",
                "other",
                name="film_type",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("nominal_process", sa.String(length=120), nullable=True),
        sa.Column("technical_documentation_url", sa.String(length=2048), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("nominal_iso > 0", name="ck_film_stock_positive_iso"),
        sa.ForeignKeyConstraint(["manufacturer_id"], ["manufacturers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_film_stocks_manufacturer_id"), "film_stocks", ["manufacturer_id"], unique=False
    )
    op.create_table(
        "products",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("manufacturer_id", sa.Uuid(), nullable=True),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column(
            "tracking_policy",
            sa.Enum(
                "individual",
                "quantity_based",
                "non_inventoried",
                name="product_tracking_policy",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["product_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["manufacturer_id"], ["manufacturers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_products_category_id"), "products", ["category_id"], unique=False)
    op.create_index(
        op.f("ix_products_manufacturer_id"), "products", ["manufacturer_id"], unique=False
    )
    op.create_table(
        "film_products",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("film_stock_id", sa.Uuid(), nullable=False),
        sa.Column(
            "format",
            sa.Enum(
                "135",
                "120",
                "127",
                "sheet",
                "other",
                name="film_format",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("exposure_count", sa.Integer(), nullable=True),
        sa.Column("length_mm", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("package_count", sa.Integer(), nullable=False),
        sa.Column("packaging_notes", sa.Text(), nullable=True),
        sa.CheckConstraint("exposure_count > 0", name="ck_film_product_positive_exposures"),
        sa.CheckConstraint("length_mm > 0", name="ck_film_product_positive_length"),
        sa.CheckConstraint("package_count > 0", name="ck_film_product_positive_package_count"),
        sa.ForeignKeyConstraint(["film_stock_id"], ["film_stocks.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("product_id"),
    )
    op.create_index(
        op.f("ix_film_products_film_stock_id"), "film_products", ["film_stock_id"], unique=False
    )
    op.create_table(
        "product_identifiers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "ean_8",
                "ean_13",
                "upc_a",
                "gtin_14",
                "manufacturer_sku",
                "retailer_sku",
                "internal",
                name="identifier_type",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("namespace", sa.String(length=120), nullable=False),
        sa.Column("value", sa.String(length=120), nullable=False),
        sa.Column("lookup_value", sa.String(length=120), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint(
            "(kind <> 'retailer_sku' OR namespace = 'supplier:' || CAST(supplier_id AS text)) "
            "AND (kind <> 'manufacturer_sku' OR namespace LIKE 'manufacturer:%') "
            "AND (kind <> 'internal' OR namespace LIKE 'internal:%')",
            name="ck_identifier_namespace",
        ),
        sa.CheckConstraint(
            "(kind = 'retailer_sku') = (supplier_id IS NOT NULL)",
            name="ck_identifier_supplier_scope",
        ),
        sa.CheckConstraint(
            "(kind IN ('ean_8', 'ean_13', 'upc_a', 'gtin_14')) = (namespace = 'gtin')",
            name="ck_identifier_gtin_scope",
        ),
        sa.CheckConstraint(
            "(namespace = 'gtin' AND lookup_value = lpad(value, 14, '0') AND value ~ "
            "'^[0-9]+$' AND length(value) = CASE kind WHEN 'ean_8' THEN 8 "
            "WHEN 'upc_a' THEN 12 WHEN 'ean_13' THEN 13 WHEN 'gtin_14' THEN 14 END) "
            "OR (namespace <> 'gtin' AND lookup_value = value)",
            name="ck_identifier_lookup_value",
        ),
        sa.CheckConstraint(
            "NOT is_primary OR kind = 'manufacturer_sku'", name="ck_identifier_primary_kind"
        ),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("namespace", "lookup_value", name="uq_identifier_namespace_value"),
    )
    op.create_index(
        op.f("ix_product_identifiers_product_id"),
        "product_identifiers",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_identifiers_supplier_id"),
        "product_identifiers",
        ["supplier_id"],
        unique=False,
    )
    op.create_index(
        "uq_identifier_primary_manufacturer_sku",
        "product_identifiers",
        ["product_id"],
        unique=True,
        postgresql_where=sa.text("is_primary"),
    )
    op.create_table(
        "supplier_products",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("supplier_sku", sa.String(length=120), nullable=True),
        sa.Column("product_url", sa.String(length=2048), nullable=True),
        sa.Column("last_price", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column(
            "availability",
            sa.Enum(
                "in_stock",
                "out_of_stock",
                "backorder",
                "preorder",
                "discontinued",
                name="supplier_availability",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(last_price IS NULL) = (currency IS NULL)", name="ck_supplier_listing_currency"
        ),
        sa.CheckConstraint(
            "(observed_at IS NOT NULL) = (last_price IS NOT NULL OR availability IS NOT NULL)",
            name="ck_supplier_listing_observation",
        ),
        sa.CheckConstraint("last_price >= 0", name="ck_supplier_listing_price"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("supplier_id", "product_id", name="uq_supplier_product"),
        sa.UniqueConstraint("supplier_id", "supplier_sku", name="uq_supplier_listing_sku"),
    )
    op.create_index(
        op.f("ix_supplier_products_product_id"), "supplier_products", ["product_id"], unique=False
    )

    categories = sa.table(
        "product_categories",
        sa.column("id", sa.Uuid()),
        sa.column("slug", sa.String()),
        sa.column("name", sa.String()),
    )
    names = (
        "Photographic film",
        "Photochemistry",
        "Raw chemical reagents",
        "Photographic equipment",
        "Laboratory equipment",
        "Archival materials",
        "Electronic components",
        "General consumables",
    )
    op.bulk_insert(
        categories,
        [
            {
                "id": uuid5(NAMESPACE_URL, f"urn:argent:category:{name.lower().replace(' ', '-')}"),
                "name": name,
                "slug": name.lower().replace(" ", "-"),
            }
            for name in names
        ],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_supplier_products_product_id"), table_name="supplier_products")
    op.drop_table("supplier_products")
    op.drop_index(
        "uq_identifier_primary_manufacturer_sku",
        table_name="product_identifiers",
        postgresql_where=sa.text("is_primary"),
    )
    op.drop_index(op.f("ix_product_identifiers_supplier_id"), table_name="product_identifiers")
    op.drop_index(op.f("ix_product_identifiers_product_id"), table_name="product_identifiers")
    op.drop_table("product_identifiers")
    op.drop_index(op.f("ix_film_products_film_stock_id"), table_name="film_products")
    op.drop_table("film_products")
    op.drop_index(op.f("ix_products_manufacturer_id"), table_name="products")
    op.drop_index(op.f("ix_products_category_id"), table_name="products")
    op.drop_table("products")
    op.drop_index(op.f("ix_film_stocks_manufacturer_id"), table_name="film_stocks")
    op.drop_table("film_stocks")
    op.drop_table("suppliers")
    op.drop_index(op.f("ix_product_categories_parent_id"), table_name="product_categories")
    op.drop_table("product_categories")
    op.drop_table("manufacturers")
