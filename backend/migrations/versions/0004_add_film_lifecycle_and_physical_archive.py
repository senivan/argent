"""add film lifecycle and physical archive."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "film_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("result_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "photo_projects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_on", sa.Date(), nullable=True),
        sa.Column("end_on", sa.Date(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("end_on >= start_on", name="ck_photo_project_dates"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "film_archive_binders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("formats", postgresql.ARRAY(sa.String(length=12)), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("cardinality(formats) > 0", name="ck_binder_has_formats"),
        sa.ForeignKeyConstraint(["location_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "film_containers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "tray_position",
                "exposed_film_pod",
                "canister",
                "other",
                name="film_container_type",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("formats", postgresql.ARRAY(sa.String(length=12)), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column(
            "light_protection",
            sa.Enum(
                "unknown",
                "unverified",
                "verified",
                name="light_protection",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "moisture_barrier",
            sa.Enum(
                "unknown",
                "unverified",
                "verified",
                name="moisture_barrier",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "mechanical_protection",
            sa.Enum(
                "unknown",
                "unverified",
                "verified",
                name="mechanical_protection",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("protection_notes", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("capacity > 0", name="ck_container_capacity"),
        sa.CheckConstraint("cardinality(formats) > 0", name="ck_container_has_formats"),
        sa.ForeignKeyConstraint(["location_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index(
        op.f("ix_film_containers_location_id"), "film_containers", ["location_id"], unique=False
    )
    op.create_table(
        "film_archive_sleeves",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("binder_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "format",
            sa.Enum(
                "135",
                "120",
                "127",
                "sheet",
                "other",
                name="film_sleeve_format",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("product_id", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("position > 0", name="ck_archive_sleeve_position"),
        sa.ForeignKeyConstraint(["binder_id"], ["film_archive_binders.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("binder_id", "position", name="uq_archive_sleeve_position"),
    )
    op.create_index(
        op.f("ix_film_archive_sleeves_binder_id"),
        "film_archive_sleeves",
        ["binder_id"],
        unique=False,
    )
    op.create_table(
        "lab_equipment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=True),
        sa.Column("lot_id", sa.Uuid(), nullable=True),
        sa.Column(
            "category",
            sa.Enum(
                "camera",
                "lens",
                "development_tank",
                "thermometer",
                "sensor",
                "other",
                name="equipment_category",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("manufacturer", sa.String(length=200), nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False),
        sa.Column("serial_number", sa.String(length=120), nullable=True),
        sa.Column("acquired_on", sa.Date(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "operational",
                "needs_service",
                "retired",
                name="equipment_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["location_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index(op.f("ix_lab_equipment_lot_id"), "lab_equipment", ["lot_id"], unique=False)
    op.create_table(
        "lab_cameras",
        sa.Column("equipment_id", sa.Uuid(), nullable=False),
        sa.Column("formats", postgresql.ARRAY(sa.String(length=12)), nullable=False),
        sa.Column("lens_mount", sa.String(length=120), nullable=True),
        sa.Column("fixed_lens", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("cardinality(formats) > 0", name="ck_camera_has_formats"),
        sa.ForeignKeyConstraint(["equipment_id"], ["lab_equipment.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("equipment_id"),
    )
    op.create_table(
        "film_rolls",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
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
                name="film_roll_format",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("lot_id", sa.Uuid(), nullable=True),
        sa.Column("lot_position", sa.Integer(), nullable=True),
        sa.Column("emulsion_batch", sa.String(length=120), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column("acquired_on", sa.Date(), nullable=True),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "state",
            sa.Enum(
                "unexposed",
                "loaded",
                "partially_exposed",
                "exposed",
                "awaiting_development",
                "developed",
                "lost",
                "discarded",
                name="film_roll_state",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("owner_reference", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("exposed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(lot_id IS NULL AND lot_position IS NULL) OR "
            "(lot_id IS NOT NULL AND lot_position IS NOT NULL AND lot_position > 0)",
            name="ck_film_roll_lot_position",
        ),
        sa.CheckConstraint("priority BETWEEN 0 AND 3", name="ck_film_roll_priority"),
        sa.ForeignKeyConstraint(["film_stock_id"], ["film_stocks.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["lot_id"], ["inventory_lots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["film_products.product_id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("lot_id", "lot_position", name="uq_film_roll_lot_position"),
    )
    op.create_index(
        op.f("ix_film_rolls_film_stock_id"), "film_rolls", ["film_stock_id"], unique=False
    )
    op.create_index(op.f("ix_film_rolls_lot_id"), "film_rolls", ["lot_id"], unique=False)
    op.create_index(op.f("ix_film_rolls_product_id"), "film_rolls", ["product_id"], unique=False)
    op.create_index(op.f("ix_film_rolls_state"), "film_rolls", ["state"], unique=False)
    op.create_table(
        "film_archived_negatives",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roll_id", sa.Uuid(), nullable=False),
        sa.Column("sleeve_id", sa.Uuid(), nullable=False),
        sa.Column("strip_start", sa.Integer(), nullable=True),
        sa.Column("strip_end", sa.Integer(), nullable=True),
        sa.Column("frame_start", sa.Integer(), nullable=True),
        sa.Column("frame_end", sa.Integer(), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "frame_start >= 0 AND frame_end >= frame_start", name="ck_archive_frames"
        ),
        sa.CheckConstraint(
            "strip_start > 0 AND strip_end >= strip_start", name="ck_archive_strips"
        ),
        sa.ForeignKeyConstraint(["roll_id"], ["film_rolls.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["sleeve_id"], ["film_archive_sleeves.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sleeve_id", name="uq_archive_sleeve_content"),
    )
    op.create_index(
        op.f("ix_film_archived_negatives_roll_id"),
        "film_archived_negatives",
        ["roll_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_film_archived_negatives_sleeve_id"),
        "film_archived_negatives",
        ["sleeve_id"],
        unique=False,
    )
    op.create_table(
        "film_camera_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roll_id", sa.Uuid(), nullable=False),
        sa.Column("camera_id", sa.Uuid(), nullable=False),
        sa.Column("loaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("unloaded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "prior_state",
            sa.Enum(
                "unexposed",
                "loaded",
                "partially_exposed",
                "exposed",
                "awaiting_development",
                "developed",
                "lost",
                "discarded",
                name="film_assignment_prior_state",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("intended_ei", sa.Integer(), nullable=False),
        sa.Column("actual_ei", sa.Integer(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("intended_ei > 0 AND actual_ei > 0", name="ck_film_assignment_ei"),
        sa.CheckConstraint("unloaded_at >= loaded_at", name="ck_camera_assignment_interval"),
        sa.ForeignKeyConstraint(["camera_id"], ["lab_cameras.equipment_id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["photo_projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["roll_id"], ["film_rolls.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_film_camera_assignments_camera_id"),
        "film_camera_assignments",
        ["camera_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_film_camera_assignments_project_id"),
        "film_camera_assignments",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_film_camera_assignments_roll_id"),
        "film_camera_assignments",
        ["roll_id"],
        unique=False,
    )
    op.create_index(
        "uq_film_camera_open",
        "film_camera_assignments",
        ["camera_id"],
        unique=True,
        postgresql_where=sa.text("unloaded_at IS NULL"),
    )
    op.create_index(
        "uq_film_roll_assignment_open",
        "film_camera_assignments",
        ["roll_id"],
        unique=True,
        postgresql_where=sa.text("unloaded_at IS NULL"),
    )
    op.create_table(
        "film_external_development",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roll_id", sa.Uuid(), nullable=False),
        sa.Column("laboratory", sa.String(length=200), nullable=True),
        sa.Column("developed_on", sa.Date(), nullable=True),
        sa.Column("process", sa.String(length=120), nullable=True),
        sa.Column("developer", sa.String(length=200), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("temperature_c", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("duration_seconds > 0", name="ck_external_development_duration"),
        sa.ForeignKeyConstraint(["roll_id"], ["film_rolls.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_film_external_development_roll_id"),
        "film_external_development",
        ["roll_id"],
        unique=False,
    )
    op.create_table(
        "film_lifecycle_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roll_id", sa.Uuid(), nullable=False),
        sa.Column(
            "previous_state",
            sa.Enum(
                "unexposed",
                "loaded",
                "partially_exposed",
                "exposed",
                "awaiting_development",
                "developed",
                "lost",
                "discarded",
                name="film_event_previous_state",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column(
            "new_state",
            sa.Enum(
                "unexposed",
                "loaded",
                "partially_exposed",
                "exposed",
                "awaiting_development",
                "developed",
                "lost",
                "discarded",
                name="film_event_new_state",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor", sa.String(length=200), nullable=False),
        sa.Column("operation", sa.String(length=32), nullable=False),
        sa.Column("operation_id", sa.Uuid(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["roll_id"], ["film_rolls.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_film_lifecycle_events_roll_id"), "film_lifecycle_events", ["roll_id"], unique=False
    )
    op.create_table(
        "film_storage_intervals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roll_id", sa.Uuid(), nullable=False),
        sa.Column("container_id", sa.Uuid(), nullable=True),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("placed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("removed_at >= placed_at", name="ck_film_storage_interval"),
        sa.ForeignKeyConstraint(["container_id"], ["film_containers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["location_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["roll_id"], ["film_rolls.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_film_storage_intervals_container_id"),
        "film_storage_intervals",
        ["container_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_film_storage_intervals_location_id"),
        "film_storage_intervals",
        ["location_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_film_storage_intervals_roll_id"),
        "film_storage_intervals",
        ["roll_id"],
        unique=False,
    )
    op.create_index(
        "uq_film_roll_storage_open",
        "film_storage_intervals",
        ["roll_id"],
        unique=True,
        postgresql_where=sa.text("removed_at IS NULL"),
    )
    op.create_table(
        "film_exposures",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("roll_id", sa.Uuid(), nullable=False),
        sa.Column("assignment_id", sa.Uuid(), nullable=True),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("ei", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exposed_frames", sa.Integer(), nullable=True),
        sa.Column("intention", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("ended_at >= started_at", name="ck_film_exposure_interval"),
        sa.CheckConstraint("exposed_frames >= 0 AND ei > 0", name="ck_film_exposure_values"),
        sa.ForeignKeyConstraint(
            ["assignment_id"], ["film_camera_assignments.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["photo_projects.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["roll_id"], ["film_rolls.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("assignment_id"),
    )
    op.create_index(
        op.f("ix_film_exposures_project_id"), "film_exposures", ["project_id"], unique=False
    )
    op.create_index(op.f("ix_film_exposures_roll_id"), "film_exposures", ["roll_id"], unique=False)
    op.execute("""
        CREATE FUNCTION reject_film_lifecycle_changes() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Film lifecycle events are immutable';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER film_lifecycle_events_immutable
        BEFORE UPDATE OR DELETE OR TRUNCATE ON film_lifecycle_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_film_lifecycle_changes()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER film_lifecycle_events_immutable ON film_lifecycle_events")
    op.execute("DROP FUNCTION reject_film_lifecycle_changes()")
    op.drop_index(op.f("ix_film_exposures_roll_id"), table_name="film_exposures")
    op.drop_index(op.f("ix_film_exposures_project_id"), table_name="film_exposures")
    op.drop_table("film_exposures")
    op.drop_index(
        "uq_film_roll_storage_open",
        table_name="film_storage_intervals",
        postgresql_where=sa.text("removed_at IS NULL"),
    )
    op.drop_index(op.f("ix_film_storage_intervals_roll_id"), table_name="film_storage_intervals")
    op.drop_index(
        op.f("ix_film_storage_intervals_location_id"), table_name="film_storage_intervals"
    )
    op.drop_index(
        op.f("ix_film_storage_intervals_container_id"), table_name="film_storage_intervals"
    )
    op.drop_table("film_storage_intervals")
    op.drop_index(op.f("ix_film_lifecycle_events_roll_id"), table_name="film_lifecycle_events")
    op.drop_table("film_lifecycle_events")
    op.drop_index(
        op.f("ix_film_external_development_roll_id"), table_name="film_external_development"
    )
    op.drop_table("film_external_development")
    op.drop_index(
        "uq_film_roll_assignment_open",
        table_name="film_camera_assignments",
        postgresql_where=sa.text("unloaded_at IS NULL"),
    )
    op.drop_index(
        "uq_film_camera_open",
        table_name="film_camera_assignments",
        postgresql_where=sa.text("unloaded_at IS NULL"),
    )
    op.drop_index(op.f("ix_film_camera_assignments_roll_id"), table_name="film_camera_assignments")
    op.drop_index(
        op.f("ix_film_camera_assignments_project_id"), table_name="film_camera_assignments"
    )
    op.drop_index(
        op.f("ix_film_camera_assignments_camera_id"), table_name="film_camera_assignments"
    )
    op.drop_table("film_camera_assignments")
    op.drop_index(
        op.f("ix_film_archived_negatives_sleeve_id"), table_name="film_archived_negatives"
    )
    op.drop_index(op.f("ix_film_archived_negatives_roll_id"), table_name="film_archived_negatives")
    op.drop_table("film_archived_negatives")
    op.drop_index(op.f("ix_film_rolls_state"), table_name="film_rolls")
    op.drop_index(op.f("ix_film_rolls_product_id"), table_name="film_rolls")
    op.drop_index(op.f("ix_film_rolls_lot_id"), table_name="film_rolls")
    op.drop_index(op.f("ix_film_rolls_film_stock_id"), table_name="film_rolls")
    op.drop_table("film_rolls")
    op.drop_table("lab_cameras")
    op.drop_index(op.f("ix_lab_equipment_lot_id"), table_name="lab_equipment")
    op.drop_table("lab_equipment")
    op.drop_index(op.f("ix_film_archive_sleeves_binder_id"), table_name="film_archive_sleeves")
    op.drop_table("film_archive_sleeves")
    op.drop_index(op.f("ix_film_containers_location_id"), table_name="film_containers")
    op.drop_table("film_containers")
    op.drop_table("film_archive_binders")
    op.drop_table("photo_projects")
    op.drop_table("film_requests")
