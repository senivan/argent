"""Add versioned development recipes."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "development_recipes",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
    )
    op.create_table(
        "development_recipe_versions",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("recipe_id", sa.UUID(), sa.ForeignKey("development_recipes.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("content", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("recipe_id", "revision"),
        sa.CheckConstraint("revision > 0"),
        sa.CheckConstraint("state IN ('draft','published','superseded','retired')"),
    )
    op.execute("""
    CREATE FUNCTION guard_development_recipe() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Recipe history cannot be deleted';
      END IF;
      IF NEW.state <> OLD.state AND NOT (
        (OLD.state = 'draft' AND NEW.state IN ('published','retired')) OR
        (OLD.state = 'published' AND NEW.state IN ('superseded','retired')) OR
        (OLD.state = 'superseded' AND NEW.state = 'retired')
      ) THEN RAISE EXCEPTION 'Invalid recipe lifecycle transition'; END IF;
      IF OLD.state <> 'draft' AND
        (NEW.content IS DISTINCT FROM OLD.content OR NEW.recipe_id <> OLD.recipe_id
         OR NEW.revision <> OLD.revision OR NEW.created_at <> OLD.created_at) THEN
        RAISE EXCEPTION 'Published recipe content is immutable';
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER development_recipe_immutable BEFORE UPDATE OR DELETE
    ON development_recipe_versions FOR EACH ROW EXECUTE FUNCTION guard_development_recipe();
    """)


def downgrade():
    op.drop_table("development_recipe_versions")
    op.execute("DROP FUNCTION guard_development_recipe()")
    op.drop_table("development_recipes")
