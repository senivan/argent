from datetime import datetime
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from argent.integrations.postgres import Base


class Frame(Base):
    __tablename__ = "photo_frames"
    __table_args__ = (sa.UniqueConstraint("roll_id", "position"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    request_id: Mapped[UUID] = mapped_column(unique=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    roll_id: Mapped[UUID] = mapped_column(sa.ForeignKey("film_rolls.id"), index=True)
    position: Mapped[str] = mapped_column(sa.String(120))
    format: Mapped[str | None] = mapped_column(sa.String(120))
    orientation: Mapped[str | None] = mapped_column(sa.String(40))
    exposure: Mapped[dict | None] = mapped_column(JSONB)
    project_id: Mapped[UUID | None] = mapped_column(sa.ForeignKey("photo_projects.id"))
    negative_id: Mapped[UUID | None] = mapped_column(sa.ForeignKey("film_archived_negatives.id"))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class CalibrationObject(Base):
    __tablename__ = "photo_calibration_objects"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class MediaAsset(Base):
    __tablename__ = "photo_media_assets"
    __table_args__ = (
        sa.CheckConstraint("(frame_id IS NULL) <> (calibration_id IS NULL)"),
        sa.UniqueConstraint("immich_asset_id"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    request_id: Mapped[UUID] = mapped_column(unique=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    frame_id: Mapped[UUID | None] = mapped_column(sa.ForeignKey("photo_frames.id"), index=True)
    calibration_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("photo_calibration_objects.id")
    )
    immich_asset_id: Mapped[UUID | None]
    role: Mapped[str] = mapped_column(sa.String(40))
    original_filename: Mapped[str] = mapped_column(sa.String(255))
    file_format: Mapped[str | None] = mapped_column(sa.String(200))
    checksum: Mapped[str | None] = mapped_column(sa.String(40))
    state: Mapped[str] = mapped_column(sa.String(20))
    details: Mapped[dict] = mapped_column(JSONB)
    ingested_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    detached_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(sa.Text)
