"""Add physical frames and Immich media references."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "photo_frames",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("request_id", sa.UUID(), nullable=False, unique=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("roll_id", sa.UUID(), sa.ForeignKey("film_rolls.id"), nullable=False),
        sa.Column("position", sa.String(120), nullable=False),
        sa.Column("format", sa.String(120)),
        sa.Column("orientation", sa.String(40)),
        sa.Column("exposure", JSONB()),
        sa.Column("project_id", sa.UUID(), sa.ForeignKey("photo_projects.id")),
        sa.Column("negative_id", sa.UUID(), sa.ForeignKey("film_archived_negatives.id")),
        sa.Column("notes", sa.Text()),
        sa.UniqueConstraint("roll_id", "position"),
    )
    op.create_index(op.f("ix_photo_frames_roll_id"), "photo_frames", ["roll_id"])
    op.create_table(
        "photo_calibration_objects",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("notes", sa.Text()),
    )
    op.create_table(
        "photo_media_assets",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("request_id", sa.UUID(), nullable=False, unique=True),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("frame_id", sa.UUID(), sa.ForeignKey("photo_frames.id")),
        sa.Column("calibration_id", sa.UUID(), sa.ForeignKey("photo_calibration_objects.id")),
        sa.Column("immich_asset_id", sa.UUID(), unique=True),
        sa.Column("role", sa.String(40), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("file_format", sa.String(200)),
        sa.Column("checksum", sa.String(40)),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("details", JSONB(), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detached_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text()),
        sa.CheckConstraint("(frame_id IS NULL) <> (calibration_id IS NULL)"),
    )
    op.create_index(op.f("ix_photo_media_assets_frame_id"), "photo_media_assets", ["frame_id"])


def downgrade():
    op.drop_table("photo_media_assets")
    op.drop_table("photo_calibration_objects")
    op.drop_table("photo_frames")
