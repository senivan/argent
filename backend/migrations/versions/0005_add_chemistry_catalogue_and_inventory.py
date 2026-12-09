"""add chemistry catalogue and inventory metadata."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chemical_substances",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("formula", sa.String(length=120), nullable=True),
        sa.Column("molar_mass_g_mol", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("purity_percent", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("hydrate_form", sa.String(length=120), nullable=True),
        sa.Column("sds_url", sa.Text(), nullable=True),
        sa.Column("technical_url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("molar_mass_g_mol > 0", name="ck_chemical_substance_molar_mass"),
        sa.CheckConstraint(
            "purity_percent > 0 AND purity_percent <= 100", name="ck_chemical_purity"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "chemical_containers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("material", sa.String(length=120), nullable=True),
        sa.Column("capacity_ml", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("protection", sa.Text(), nullable=True),
        sa.Column("protection_source_url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("capacity_ml > 0", name="ck_chemical_container_capacity"),
        sa.ForeignKeyConstraint(["location_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_chemical_containers_location_id"),
        "chemical_containers",
        ["location_id"],
        unique=False,
    )
    op.create_index(
        "uq_chemical_container_code_ci",
        "chemical_containers",
        [sa.literal_column("lower(code)")],
        unique=True,
    )
    op.create_table(
        "chemical_substance_identifiers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("substance_id", sa.Uuid(), nullable=False),
        sa.Column("namespace", sa.String(length=40), nullable=False),
        sa.Column("value", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(["substance_id"], ["chemical_substances.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("namespace", "value", name="uq_chemical_identifier"),
    )
    op.create_index(
        op.f("ix_chemical_substance_identifiers_substance_id"),
        "chemical_substance_identifiers",
        ["substance_id"],
        unique=False,
    )
    op.create_table(
        "chemical_products",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column(
            "form",
            sa.Enum(
                "liquid_concentrate",
                "powder",
                "processing_kit",
                "ready_to_use",
                "raw_reagent",
                "other",
                name="chemical_form",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "role",
            sa.Enum(
                "developer",
                "fixer",
                "bleach",
                "stop_bath",
                "wetting_agent",
                "wash_aid",
                "reagent",
                "multiple",
                "other",
                name="chemical_role",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("substance_id", sa.Uuid(), nullable=True),
        sa.Column("supplied_quantity", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column(
            "supplied_unit",
            sa.Enum(
                "g",
                "kg",
                "mL",
                "L",
                name="chemical_supplied_unit",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column("sds_url", sa.Text(), nullable=True),
        sa.Column("technical_url", sa.Text(), nullable=True),
        sa.Column("storage_requirements", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "(supplied_quantity IS NULL) = (supplied_unit IS NULL)",
            name="ck_chemical_supplied_pair",
        ),
        sa.CheckConstraint("supplied_quantity > 0", name="ck_chemical_supplied_quantity"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["substance_id"], ["chemical_substances.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("product_id"),
    )
    op.create_table(
        "chemical_ingredients",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("substance_id", sa.Uuid(), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("reported_amount", sa.String(length=120), nullable=True),
        sa.ForeignKeyConstraint(
            ["product_id"], ["chemical_products.product_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["substance_id"], ["chemical_substances.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("product_id", "substance_id", name="uq_chemical_ingredient"),
    )
    op.create_index(
        op.f("ix_chemical_ingredients_product_id"),
        "chemical_ingredients",
        ["product_id"],
        unique=False,
    )
    op.create_table(
        "chemical_kit_components",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kit_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "unit",
            sa.Enum(
                "g",
                "kg",
                "mL",
                "L",
                name="chemical_component_unit",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.CheckConstraint("kit_id <> product_id", name="ck_chemical_kit_self"),
        sa.CheckConstraint("quantity > 0", name="ck_chemical_kit_quantity"),
        sa.ForeignKeyConstraint(["kit_id"], ["chemical_products.product_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["product_id"], ["chemical_products.product_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kit_id", "label", name="uq_chemical_kit_label"),
    )
    op.create_index(
        op.f("ix_chemical_kit_components_kit_id"),
        "chemical_kit_components",
        ["kit_id"],
        unique=False,
    )
    op.create_table(
        "chemical_lot_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("opened_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("manufacturer_lot_code", sa.String(length=120), nullable=True),
        sa.Column("container_id", sa.Uuid(), nullable=True),
        sa.Column(
            "condition",
            sa.Enum(
                "unknown",
                "intact",
                "changed",
                "damaged",
                name="chemical_event_condition",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["container_id"], ["chemical_containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_chemical_lot_events_lot_id"), "chemical_lot_events", ["lot_id"], unique=False
    )
    op.create_table(
        "chemical_unpacks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("parent_lot_id", sa.Uuid(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("package_count", sa.Integer(), nullable=False),
        sa.Column("reversed_id", sa.Uuid(), nullable=True),
        sa.Column("reversal_digest", sa.String(length=64), nullable=True),
        sa.CheckConstraint("package_count > 0", name="ck_chemical_unpack_quantity"),
        sa.ForeignKeyConstraint(["parent_lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reversed_id"),
    )
    op.create_index(
        op.f("ix_chemical_unpacks_parent_lot_id"),
        "chemical_unpacks",
        ["parent_lot_id"],
        unique=False,
    )
    op.create_table(
        "chemical_lots",
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column("unpack_id", sa.Uuid(), nullable=True),
        sa.Column("component_label", sa.String(length=150), nullable=True),
        sa.Column("container_id", sa.Uuid(), nullable=True),
        sa.Column("opened_on", sa.Date(), nullable=True),
        sa.Column(
            "condition",
            sa.Enum(
                "unknown",
                "intact",
                "changed",
                "damaged",
                name="chemical_condition",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("storage_requirements", sa.Text(), nullable=True),
        sa.Column("concentration_value", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("concentration_unit", sa.String(length=24), nullable=True),
        sa.Column("sds_url", sa.Text(), nullable=True),
        sa.Column("technical_url", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "(concentration_value IS NULL) = (concentration_unit IS NULL)",
            name="ck_chemical_conc_pair",
        ),
        sa.CheckConstraint("concentration_value > 0", name="ck_chemical_concentration"),
        sa.ForeignKeyConstraint(["container_id"], ["chemical_containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["unpack_id"], ["chemical_unpacks.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("lot_id"),
        sa.UniqueConstraint("container_id"),
    )
    op.create_index(
        op.f("ix_chemical_lots_unpack_id"), "chemical_lots", ["unpack_id"], unique=False
    )
    op.execute("""
        CREATE FUNCTION reject_chemical_lot_event_changes() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Chemical lot events are immutable';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER chemical_lot_events_immutable
        BEFORE UPDATE OR DELETE OR TRUNCATE ON chemical_lot_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_chemical_lot_event_changes()
    """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM chemical_unpacks) THEN
                RAISE EXCEPTION 'Restore a backup to preserve package registration provenance';
            END IF;
        END;
        $$
    """)
    op.execute("DROP TRIGGER chemical_lot_events_immutable ON chemical_lot_events")
    op.execute("DROP FUNCTION reject_chemical_lot_event_changes()")
    op.drop_index(op.f("ix_chemical_lots_unpack_id"), table_name="chemical_lots")
    op.drop_table("chemical_lots")
    op.drop_index(op.f("ix_chemical_unpacks_parent_lot_id"), table_name="chemical_unpacks")
    op.drop_table("chemical_unpacks")
    op.drop_index(op.f("ix_chemical_lot_events_lot_id"), table_name="chemical_lot_events")
    op.drop_table("chemical_lot_events")
    op.drop_index(op.f("ix_chemical_kit_components_kit_id"), table_name="chemical_kit_components")
    op.drop_table("chemical_kit_components")
    op.drop_index(op.f("ix_chemical_ingredients_product_id"), table_name="chemical_ingredients")
    op.drop_table("chemical_ingredients")
    op.drop_table("chemical_products")
    op.drop_index(
        op.f("ix_chemical_substance_identifiers_substance_id"),
        table_name="chemical_substance_identifiers",
    )
    op.drop_table("chemical_substance_identifiers")
    op.drop_index("uq_chemical_container_code_ci", table_name="chemical_containers")
    op.drop_index(op.f("ix_chemical_containers_location_id"), table_name="chemical_containers")
    op.drop_table("chemical_containers")
    op.drop_table("chemical_substances")
