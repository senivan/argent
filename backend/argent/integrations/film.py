from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from argent.domain.catalogue import FilmFormat
from argent.domain.film import (
    ContainerType,
    EquipmentCategory,
    EquipmentStatus,
    Protection,
    RollState,
)
from argent.integrations.catalogue import enum_column
from argent.integrations.postgres import Base

TZ = sa.DateTime(timezone=True)


def reference(table: str, key: str = "id"):
    return sa.ForeignKey(f"{table}.{key}", ondelete="RESTRICT")


class Project(Base):
    __tablename__ = "photo_projects"
    __table_args__ = (sa.CheckConstraint("end_on >= start_on", name="ck_photo_project_dates"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200), unique=True)
    description: Mapped[str | None] = mapped_column(sa.Text)
    start_on: Mapped[date | None]
    end_on: Mapped[date | None]
    active: Mapped[bool]


class Equipment(Base):
    __tablename__ = "lab_equipment"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(80), unique=True)
    product_id: Mapped[UUID | None] = mapped_column(reference("products"))
    lot_id: Mapped[UUID | None] = mapped_column(reference("inventory_lots"), index=True)
    category: Mapped[EquipmentCategory] = mapped_column(
        enum_column(EquipmentCategory, "equipment_category")
    )
    manufacturer: Mapped[str] = mapped_column(sa.String(200))
    model: Mapped[str] = mapped_column(sa.String(200))
    serial_number: Mapped[str | None] = mapped_column(sa.String(120))
    acquired_on: Mapped[date | None]
    location_id: Mapped[UUID | None] = mapped_column(reference("storage_locations"))
    status: Mapped[EquipmentStatus] = mapped_column(
        enum_column(EquipmentStatus, "equipment_status")
    )
    notes: Mapped[str | None] = mapped_column(sa.Text)


class Camera(Base):
    __tablename__ = "lab_cameras"
    __table_args__ = (sa.CheckConstraint("cardinality(formats) > 0", name="ck_camera_has_formats"),)

    equipment_id: Mapped[UUID] = mapped_column(reference("lab_equipment"), primary_key=True)
    formats: Mapped[list[str]] = mapped_column(ARRAY(sa.String(12)))
    lens_mount: Mapped[str | None] = mapped_column(sa.String(120))
    fixed_lens: Mapped[str | None] = mapped_column(sa.String(120))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class StorageContainer(Base):
    __tablename__ = "film_containers"
    __table_args__ = (
        sa.CheckConstraint("capacity > 0", name="ck_container_capacity"),
        sa.CheckConstraint("cardinality(formats) > 0", name="ck_container_has_formats"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(80), unique=True)
    kind: Mapped[ContainerType] = mapped_column(enum_column(ContainerType, "film_container_type"))
    formats: Mapped[list[str]] = mapped_column(ARRAY(sa.String(12)))
    capacity: Mapped[int]
    location_id: Mapped[UUID] = mapped_column(reference("storage_locations"), index=True)
    light_protection: Mapped[Protection] = mapped_column(
        enum_column(Protection, "light_protection")
    )
    moisture_barrier: Mapped[Protection] = mapped_column(
        enum_column(Protection, "moisture_barrier")
    )
    mechanical_protection: Mapped[Protection] = mapped_column(
        enum_column(Protection, "mechanical_protection")
    )
    protection_notes: Mapped[str | None] = mapped_column(sa.Text)
    active: Mapped[bool]


class FilmRoll(Base):
    __tablename__ = "film_rolls"
    __table_args__ = (
        sa.CheckConstraint("priority BETWEEN 0 AND 3", name="ck_film_roll_priority"),
        sa.UniqueConstraint("lot_id", "lot_position", name="uq_film_roll_lot_position"),
        sa.CheckConstraint(
            "(lot_id IS NULL AND lot_position IS NULL) OR "
            "(lot_id IS NOT NULL AND lot_position IS NOT NULL AND lot_position > 0)",
            name="ck_film_roll_lot_position",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(80), unique=True)
    product_id: Mapped[UUID] = mapped_column(reference("film_products", "product_id"), index=True)
    film_stock_id: Mapped[UUID] = mapped_column(reference("film_stocks"), index=True)
    format: Mapped[FilmFormat] = mapped_column(enum_column(FilmFormat, "film_roll_format"))
    lot_id: Mapped[UUID | None] = mapped_column(reference("inventory_lots"), index=True)
    lot_position: Mapped[int | None]
    emulsion_batch: Mapped[str | None] = mapped_column(sa.String(120))
    expiration_date: Mapped[date | None]
    acquired_on: Mapped[date | None]
    registered_at: Mapped[datetime] = mapped_column(TZ)
    state: Mapped[RollState] = mapped_column(enum_column(RollState, "film_roll_state"), index=True)
    owner_reference: Mapped[str | None] = mapped_column(sa.String(120))
    notes: Mapped[str | None] = mapped_column(sa.Text)
    priority: Mapped[int] = mapped_column(default=0)
    exposed_at: Mapped[datetime | None] = mapped_column(TZ)


class CameraAssignment(Base):
    __tablename__ = "film_camera_assignments"
    __table_args__ = (
        sa.Index(
            "uq_film_camera_open",
            "camera_id",
            unique=True,
            postgresql_where=sa.text("unloaded_at IS NULL"),
        ),
        sa.Index(
            "uq_film_roll_assignment_open",
            "roll_id",
            unique=True,
            postgresql_where=sa.text("unloaded_at IS NULL"),
        ),
        sa.CheckConstraint("unloaded_at >= loaded_at", name="ck_camera_assignment_interval"),
        sa.CheckConstraint("intended_ei > 0 AND actual_ei > 0", name="ck_film_assignment_ei"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roll_id: Mapped[UUID] = mapped_column(reference("film_rolls"), index=True)
    camera_id: Mapped[UUID] = mapped_column(reference("lab_cameras", "equipment_id"), index=True)
    loaded_at: Mapped[datetime] = mapped_column(TZ)
    unloaded_at: Mapped[datetime | None] = mapped_column(TZ)
    prior_state: Mapped[RollState] = mapped_column(
        enum_column(RollState, "film_assignment_prior_state")
    )
    intended_ei: Mapped[int]
    actual_ei: Mapped[int | None]
    project_id: Mapped[UUID | None] = mapped_column(reference("photo_projects"), index=True)
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ExposureRecord(Base):
    __tablename__ = "film_exposures"
    __table_args__ = (
        sa.CheckConstraint("ended_at >= started_at", name="ck_film_exposure_interval"),
        sa.CheckConstraint("exposed_frames >= 0 AND ei > 0", name="ck_film_exposure_values"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roll_id: Mapped[UUID] = mapped_column(reference("film_rolls"), index=True)
    assignment_id: Mapped[UUID | None] = mapped_column(
        reference("film_camera_assignments"), unique=True
    )
    project_id: Mapped[UUID | None] = mapped_column(reference("photo_projects"), index=True)
    ei: Mapped[int | None]
    started_at: Mapped[datetime | None] = mapped_column(TZ)
    ended_at: Mapped[datetime | None] = mapped_column(TZ)
    exposed_frames: Mapped[int | None]
    intention: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ContainerOccupancy(Base):
    __tablename__ = "film_storage_intervals"
    __table_args__ = (
        sa.Index(
            "uq_film_roll_storage_open",
            "roll_id",
            unique=True,
            postgresql_where=sa.text("removed_at IS NULL"),
        ),
        sa.CheckConstraint("removed_at >= placed_at", name="ck_film_storage_interval"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roll_id: Mapped[UUID] = mapped_column(reference("film_rolls"), index=True)
    container_id: Mapped[UUID | None] = mapped_column(reference("film_containers"), index=True)
    location_id: Mapped[UUID] = mapped_column(reference("storage_locations"), index=True)
    placed_at: Mapped[datetime] = mapped_column(TZ)
    removed_at: Mapped[datetime | None] = mapped_column(TZ)


class FilmLifecycleEvent(Base):
    __tablename__ = "film_lifecycle_events"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roll_id: Mapped[UUID] = mapped_column(reference("film_rolls"), index=True)
    previous_state: Mapped[RollState | None] = mapped_column(
        enum_column(RollState, "film_event_previous_state")
    )
    new_state: Mapped[RollState] = mapped_column(enum_column(RollState, "film_event_new_state"))
    occurred_at: Mapped[datetime] = mapped_column(TZ)
    actor: Mapped[str] = mapped_column(sa.String(200))
    operation: Mapped[str] = mapped_column(sa.String(32))
    operation_id: Mapped[UUID]
    notes: Mapped[str | None] = mapped_column(sa.Text)


class FilmRequest(Base):
    __tablename__ = "film_requests"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    result_ids: Mapped[list[UUID]] = mapped_column(ARRAY(sa.Uuid))


class ExternalDevelopment(Base):
    __tablename__ = "film_external_development"
    __table_args__ = (
        sa.CheckConstraint("duration_seconds > 0", name="ck_external_development_duration"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roll_id: Mapped[UUID] = mapped_column(reference("film_rolls"), index=True)
    laboratory: Mapped[str | None] = mapped_column(sa.String(200))
    developed_on: Mapped[date | None]
    process: Mapped[str | None] = mapped_column(sa.String(120))
    developer: Mapped[str | None] = mapped_column(sa.String(200))
    duration_seconds: Mapped[int | None]
    temperature_c: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ArchiveBinder(Base):
    __tablename__ = "film_archive_binders"
    __table_args__ = (sa.CheckConstraint("cardinality(formats) > 0", name="ck_binder_has_formats"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(80), unique=True)
    formats: Mapped[list[str]] = mapped_column(ARRAY(sa.String(12)))
    location_id: Mapped[UUID] = mapped_column(reference("storage_locations"))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ArchiveSleeve(Base):
    __tablename__ = "film_archive_sleeves"
    __table_args__ = (
        sa.UniqueConstraint("binder_id", "position", name="uq_archive_sleeve_position"),
        sa.CheckConstraint("position > 0", name="ck_archive_sleeve_position"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    binder_id: Mapped[UUID] = mapped_column(reference("film_archive_binders"), index=True)
    position: Mapped[int]
    format: Mapped[FilmFormat] = mapped_column(enum_column(FilmFormat, "film_sleeve_format"))
    product_id: Mapped[UUID | None] = mapped_column(reference("products"))
    notes: Mapped[str | None] = mapped_column(sa.Text)


class ArchivedNegative(Base):
    __tablename__ = "film_archived_negatives"
    __table_args__ = (
        sa.UniqueConstraint("sleeve_id", name="uq_archive_sleeve_content"),
        sa.CheckConstraint(
            "strip_start > 0 AND strip_end >= strip_start", name="ck_archive_strips"
        ),
        sa.CheckConstraint(
            "frame_start >= 0 AND frame_end >= frame_start", name="ck_archive_frames"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    roll_id: Mapped[UUID] = mapped_column(reference("film_rolls"), index=True)
    sleeve_id: Mapped[UUID] = mapped_column(reference("film_archive_sleeves"), index=True)
    strip_start: Mapped[int | None]
    strip_end: Mapped[int | None]
    frame_start: Mapped[int | None]
    frame_end: Mapped[int | None]
    archived_at: Mapped[datetime] = mapped_column(TZ)
    notes: Mapped[str | None] = mapped_column(sa.Text)
