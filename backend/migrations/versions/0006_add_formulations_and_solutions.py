"""add formulations and solution preparations."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "solution_formulations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "purpose",
            sa.Enum(
                "stock",
                "working",
                "replenisher",
                name="solution_purpose",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "solution_formulation_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("publication_id", sa.Uuid(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("formulation_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_by", sa.String(length=120), nullable=False),
        sa.Column("sealed", sa.Boolean(), nullable=False),
        sa.Column("output_product_id", sa.Uuid(), nullable=False),
        sa.Column("target_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "target_unit",
            sa.Enum(
                "g",
                "kg",
                "mL",
                "L",
                name="formulation_target_unit",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "method",
            sa.Enum(
                "measured_ingredients",
                "kit",
                "raw_reagents",
                "concentrate_to_water",
                "concentrate_to_final_volume",
                name="formulation_method",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("ratio_first", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("ratio_second", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("preparation_notes", sa.Text(), nullable=False),
        sa.Column("revision_notes", sa.Text(), nullable=True),
        sa.Column("constraints", sa.Text(), nullable=True),
        sa.Column("minimum_temperature_c", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("maximum_temperature_c", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.CheckConstraint(
            "(ratio_first IS NULL) = (ratio_second IS NULL) AND (ratio_first IS NULL OR "
            "(ratio_first > 0 AND ratio_second > 0))",
            name="ck_formulation_ratio",
        ),
        sa.CheckConstraint("revision > 0 AND target_quantity > 0", name="ck_formulation_target"),
        sa.ForeignKeyConstraint(
            ["formulation_id"], ["solution_formulations.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["output_product_id"], ["chemical_products.product_id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("formulation_id", "revision", name="uq_solution_formulation_revision"),
        sa.UniqueConstraint("publication_id"),
    )
    op.create_index(
        op.f("ix_solution_formulation_versions_formulation_id"),
        "solution_formulation_versions",
        ["formulation_id"],
        unique=False,
    )
    op.create_table(
        "solution_formulation_ingredients",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column(
            "unit",
            sa.Enum(
                "g",
                "kg",
                "mL",
                "L",
                name="formulation_ingredient_unit",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "measure",
            sa.Enum(
                "fixed",
                "top_up_to_final_volume",
                name="formulation_step_measure",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("instruction", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "(measure = 'fixed' AND quantity IS NOT NULL AND quantity > 0) OR (measure = "
            "'top_up_to_final_volume' AND quantity IS NULL)",
            name="ck_formulation_step_quantity",
        ),
        sa.CheckConstraint("position > 0", name="ck_formulation_step_position"),
        sa.ForeignKeyConstraint(
            ["product_id"], ["chemical_products.product_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["version_id"], ["solution_formulation_versions.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "position", name="uq_formulation_step_position"),
    )
    op.create_index(
        op.f("ix_solution_formulation_ingredients_version_id"),
        "solution_formulation_ingredients",
        ["version_id"],
        unique=False,
    )
    op.create_table(
        "prepared_solutions",
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("prepared_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operator", sa.String(length=120), nullable=False),
        sa.Column("requested_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("final_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("final_basis", sa.String(length=12), nullable=False),
        sa.Column("initial_container_id", sa.Uuid(), nullable=False),
        sa.Column("initial_location_id", sa.Uuid(), nullable=False),
        sa.Column("temperature_c", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("deviations", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("expiration_guidance", sa.Text(), nullable=True),
        sa.Column("expiration_source", sa.Text(), nullable=True),
        sa.Column(
            "capacity_basis",
            sa.Enum(
                "unknown",
                "manufacturer",
                "operator",
                name="solution_capacity_basis",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "capacity_unit",
            sa.Enum(
                "film_equivalent",
                "area_cm2",
                name="solution_capacity_unit",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column("capacity_limit", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("capacity_definition", sa.Text(), nullable=True),
        sa.Column("capacity_source", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "(capacity_basis = 'unknown' AND capacity_unit IS NULL AND capacity_limit IS NULL AND "
            "capacity_definition IS NULL AND capacity_source IS NULL) OR (capacity_basis <> "
            "'unknown' AND capacity_unit IS NOT NULL AND capacity_limit IS NOT NULL AND "
            "capacity_definition IS NOT NULL AND capacity_source IS NOT NULL)",
            name="ck_prepared_capacity_definition",
        ),
        sa.CheckConstraint("capacity_limit > 0", name="ck_prepared_capacity_limit"),
        sa.CheckConstraint(
            "requested_quantity > 0 AND final_quantity > 0", name="ck_prepared_quantities"
        ),
        sa.ForeignKeyConstraint(
            ["initial_container_id"], ["chemical_containers.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["initial_location_id"], ["storage_locations.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["version_id"], ["solution_formulation_versions.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("lot_id"),
        sa.UniqueConstraint("request_id"),
    )
    op.create_index(
        op.f("ix_prepared_solutions_version_id"), "prepared_solutions", ["version_id"], unique=False
    )
    op.create_table(
        "solution_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column(
            "action",
            sa.Enum(
                "withdraw",
                "one_shot",
                "reuse",
                "dispose",
                "transfer",
                "replenish",
                "observe",
                "ingredient",
                name="solution_event_action",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("digest", sa.String(length=64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("final_quantity", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("capacity_used", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("related_lot_id", sa.Uuid(), nullable=True),
        sa.Column("from_container_id", sa.Uuid(), nullable=True),
        sa.Column("to_container_id", sa.Uuid(), nullable=True),
        sa.Column("from_location_id", sa.Uuid(), nullable=True),
        sa.Column("to_location_id", sa.Uuid(), nullable=True),
        sa.Column("opened_on", sa.Date(), nullable=True),
        sa.Column(
            "condition",
            sa.Enum(
                "unknown",
                "intact",
                "changed",
                "damaged",
                name="solution_event_condition",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("final_quantity > 0", name="ck_solution_event_final"),
        sa.CheckConstraint("quantity > 0 AND capacity_used >= 0", name="ck_solution_event_amounts"),
        sa.ForeignKeyConstraint(
            ["from_container_id"], ["chemical_containers.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["from_location_id"], ["storage_locations.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["lot_id"], ["prepared_solutions.lot_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["related_lot_id"], ["prepared_solutions.lot_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["to_container_id"], ["chemical_containers.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["to_location_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_solution_events_lot_id"), "solution_events", ["lot_id"], unique=False)
    op.create_table(
        "solution_preparation_inputs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("solution_id", sa.Uuid(), nullable=False),
        sa.Column("ingredient_id", sa.Uuid(), nullable=False),
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("movement_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column(
            "unit",
            sa.Enum(
                "g",
                "kg",
                "mL",
                "L",
                name="actual_ingredient_unit",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="ck_actual_ingredient_quantity"),
        sa.ForeignKeyConstraint(
            ["ingredient_id"], ["solution_formulation_ingredients.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["movement_id"], ["inventory_movements.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["solution_id"], ["prepared_solutions.lot_id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["source_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("movement_id"),
        sa.UniqueConstraint(
            "solution_id", "ingredient_id", "lot_id", "source_id", name="uq_actual_ingredient_line"
        ),
    )
    op.create_index(
        op.f("ix_solution_preparation_inputs_lot_id"),
        "solution_preparation_inputs",
        ["lot_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_solution_preparation_inputs_solution_id"),
        "solution_preparation_inputs",
        ["solution_id"],
        unique=False,
    )
    op.execute("""
        CREATE FUNCTION protect_formulation_version() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'INSERT' AND NOT NEW.sealed THEN
                RETURN NEW;
            END IF;
            IF TG_OP = 'UPDATE' AND NOT OLD.sealed AND NEW.sealed
                AND (to_jsonb(NEW) - 'sealed') = (to_jsonb(OLD) - 'sealed')
                AND EXISTS (SELECT 1 FROM solution_formulation_ingredients
                            WHERE version_id = OLD.id)
            THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Published formulation versions are immutable';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER formulation_version_immutable
        BEFORE INSERT OR UPDATE OR DELETE ON solution_formulation_versions
        FOR EACH ROW EXECUTE FUNCTION protect_formulation_version()
    """)
    op.execute("""
        CREATE FUNCTION protect_formulation_step() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE published boolean;
        BEGIN
            IF TG_OP <> 'INSERT' THEN
                RAISE EXCEPTION 'Published formulation ingredients are immutable';
            END IF;
            SELECT sealed INTO published FROM solution_formulation_versions
            WHERE id = NEW.version_id FOR UPDATE;
            IF published IS DISTINCT FROM FALSE THEN
                RAISE EXCEPTION 'Published formulation ingredients are immutable';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER formulation_step_immutable
        BEFORE INSERT OR UPDATE OR DELETE ON solution_formulation_ingredients
        FOR EACH ROW EXECUTE FUNCTION protect_formulation_step()
    """)
    op.execute("""
        CREATE FUNCTION protect_solution_history() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Solution preparation and usage history is immutable';
        END;
        $$
    """)
    for table in ("prepared_solutions", "solution_preparation_inputs", "solution_events"):
        op.execute(f"""
            CREATE TRIGGER solution_history_immutable
            BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION protect_solution_history()
        """)
    for table in ("solution_formulation_versions", "solution_formulation_ingredients"):
        op.execute(f"""
            CREATE TRIGGER formulation_history_no_truncate
            BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION protect_solution_history()
        """)


def downgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM prepared_solutions) THEN
                RAISE EXCEPTION 'Restore a backup to preserve solution movement provenance';
            END IF;
        END;
        $$
    """)
    for table in ("solution_formulation_versions", "solution_formulation_ingredients"):
        op.execute(f"DROP TRIGGER formulation_history_no_truncate ON {table}")
    for table in ("prepared_solutions", "solution_preparation_inputs", "solution_events"):
        op.execute(f"DROP TRIGGER solution_history_immutable ON {table}")
    op.execute("DROP FUNCTION protect_solution_history()")
    op.execute("DROP TRIGGER formulation_step_immutable ON solution_formulation_ingredients")
    op.execute("DROP TRIGGER formulation_version_immutable ON solution_formulation_versions")
    op.execute("DROP FUNCTION protect_formulation_step()")
    op.execute("DROP FUNCTION protect_formulation_version()")
    op.drop_index(
        op.f("ix_solution_preparation_inputs_solution_id"), table_name="solution_preparation_inputs"
    )
    op.drop_index(
        op.f("ix_solution_preparation_inputs_lot_id"), table_name="solution_preparation_inputs"
    )
    op.drop_table("solution_preparation_inputs")
    op.drop_index(op.f("ix_solution_events_lot_id"), table_name="solution_events")
    op.drop_table("solution_events")
    op.drop_index(op.f("ix_prepared_solutions_version_id"), table_name="prepared_solutions")
    op.drop_table("prepared_solutions")
    op.drop_index(
        op.f("ix_solution_formulation_ingredients_version_id"),
        table_name="solution_formulation_ingredients",
    )
    op.drop_table("solution_formulation_ingredients")
    op.drop_index(
        op.f("ix_solution_formulation_versions_formulation_id"),
        table_name="solution_formulation_versions",
    )
    op.drop_table("solution_formulation_versions")
    op.drop_table("solution_formulations")
