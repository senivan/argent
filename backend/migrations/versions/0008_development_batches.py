"""Add manual development batch execution."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "development_batches",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("request_id", sa.UUID(), nullable=False, unique=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column(
            "recipe_version_id",
            sa.UUID(),
            sa.ForeignKey("development_recipe_versions.id"),
            nullable=False,
        ),
        sa.Column("tank_id", sa.UUID(), sa.ForeignKey("lab_equipment.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("plan", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "development_batch_rolls",
        sa.Column("batch_id", sa.UUID(), sa.ForeignKey("development_batches.id"), primary_key=True),
        sa.Column("roll_id", sa.UUID(), sa.ForeignKey("film_rolls.id"), primary_key=True),
        sa.Column("active", sa.Boolean(), nullable=False),
    )
    op.create_index(
        "uq_active_batch_roll",
        "development_batch_rolls",
        ["roll_id"],
        unique=True,
        postgresql_where=sa.text("active"),
    )
    op.create_table(
        "development_batch_events",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("batch_id", sa.UUID(), sa.ForeignKey("development_batches.id"), nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
    )
    op.create_index(
        op.f("ix_development_batch_events_batch_id"), "development_batch_events", ["batch_id"]
    )
    op.execute("""
    CREATE FUNCTION guard_batch_plan() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'Batch history cannot be deleted'; END IF;
      IF NEW.plan IS DISTINCT FROM OLD.plan OR NEW.recipe_version_id <> OLD.recipe_version_id
        OR NEW.code <> OLD.code OR NEW.tank_id <> OLD.tank_id
        OR NEW.created_at <> OLD.created_at THEN
        RAISE EXCEPTION 'Batch intended process and identity are immutable';
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER batch_plan_immutable BEFORE UPDATE OR DELETE ON development_batches
    FOR EACH ROW EXECUTE FUNCTION guard_batch_plan();
    CREATE FUNCTION guard_batch_history() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      RAISE EXCEPTION 'Batch observations are append-only';
    END $$;
    CREATE TRIGGER batch_history_immutable BEFORE UPDATE OR DELETE ON development_batch_events
    FOR EACH ROW EXECUTE FUNCTION guard_batch_history();
    """)


def downgrade():
    op.drop_table("development_batch_events")
    op.execute("DROP FUNCTION guard_batch_history()")
    op.drop_table("development_batch_rolls")
    op.drop_table("development_batches")
    op.execute("DROP FUNCTION guard_batch_plan()")
