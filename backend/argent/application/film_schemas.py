from datetime import UTC, date
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, Field, model_validator

from argent.application.catalogue_schemas import CatalogueSchema, Code, Name, Notes
from argent.application.inventory_schemas import RequestIdentity
from argent.domain.catalogue import FilmFormat
from argent.domain.film import (
    ContainerType,
    EquipmentCategory,
    EquipmentStatus,
    Protection,
    RollState,
)

Timestamp = Annotated[AwareDatetime, AfterValidator(lambda value: value.astimezone(UTC))]
Formats = Annotated[set[FilmFormat], Field(min_length=1)]
EI = Annotated[int, Field(gt=0, le=100_000)]
Positive = Annotated[int, Field(gt=0, le=2_147_483_647)]
Nonnegative = Annotated[int, Field(ge=0, le=2_147_483_647)]
Priority = Annotated[int, Field(ge=0, le=3)]


class Placement(CatalogueSchema):
    location_id: UUID | None = None
    container_id: UUID | None = None

    @model_validator(mode="after")
    def one_destination(self) -> Self:
        if self.location_id is not None and self.container_id is not None:
            raise ValueError("Select either a container or a direct storage location.")
        return self


class ExistingExposure(CatalogueSchema):
    ei: EI | None = None
    started_at: Timestamp | None = None
    ended_at: Timestamp | None = None
    exposed_frames: Nonnegative | None = None
    project_id: UUID | None = None
    intention: Notes | None = None
    notes: Notes | None = None

    @model_validator(mode="after")
    def known_details(self) -> Self:
        if not any(value is not None for value in self.model_dump().values()):
            raise ValueError("An exposure record needs at least one known detail.")
        if self.started_at and self.ended_at and self.ended_at < self.started_at:
            raise ValueError("Shooting end must follow its start.")
        return self


class RollRegistration(RequestIdentity):
    product_id: UUID
    state: Literal[RollState.UNEXPOSED, RollState.PARTIAL, RollState.EXPOSED, RollState.QUEUED] = (
        RollState.UNEXPOSED
    )
    acquired_on: date | None = None
    expiration_date: date | None = None
    emulsion_batch: Code | None = None
    owner_reference: Code | None = None
    exposed_at: Timestamp | None = None
    exposure: ExistingExposure | None = None
    placement: Placement | None = None


class LotMaterialization(RequestIdentity):
    rolls_per_package: Annotated[int, Field(gt=0, le=1000)]


class Store(RequestIdentity):
    action: Literal["store"]
    placement: Placement


class LoadCamera(RequestIdentity):
    action: Literal["load"]
    camera_id: UUID
    intended_ei: EI
    project_id: UUID | None = None


class FinishShooting(RequestIdentity):
    action: Literal["finish"]
    result: Literal["unexposed", "partially_exposed", "exposed"]
    actual_ei: EI | None = None
    started_at: Timestamp | None = None
    ended_at: Timestamp | None = None
    exposed_frames: Nonnegative | None = None
    intention: Notes | None = None
    placement: Placement


class QueueRoll(RequestIdentity):
    action: Literal["queue"]
    priority: Priority = 0


class DevelopmentDetails(CatalogueSchema):
    laboratory: Name | None = None
    developed_on: date | None = None
    process: Code | None = None
    developer: Name | None = None
    duration_seconds: Positive | None = None
    temperature_c: Annotated[Decimal, Field(max_digits=6, decimal_places=2)] | None = None


class Develop(RequestIdentity, DevelopmentDetails):
    action: Literal["develop"]


class ArchivePosition(CatalogueSchema):
    sleeve_id: UUID
    strip_start: Positive | None = None
    strip_end: Positive | None = None
    frame_start: Nonnegative | None = None
    frame_end: Nonnegative | None = None
    notes: Notes | None = None

    @model_validator(mode="after")
    def ordered_ranges(self) -> Self:
        for start, end in ((self.strip_start, self.strip_end), (self.frame_start, self.frame_end)):
            if end is not None and (start is None or end < start):
                raise ValueError("A range end requires a start and must follow it.")
        return self


class Archive(RequestIdentity):
    action: Literal["archive"]
    positions: Annotated[list[ArchivePosition], Field(min_length=1, max_length=100)]


class Correct(RequestIdentity):
    action: Literal["correct"]
    state: Literal[
        RollState.UNEXPOSED,
        RollState.PARTIAL,
        RollState.EXPOSED,
        RollState.QUEUED,
        RollState.LOST,
        RollState.DISCARDED,
    ]
    reason: Name
    placement: Placement | None = None


Operation = Annotated[
    Store | LoadCamera | FinishShooting | QueueRoll | Develop | Archive | Correct,
    Field(discriminator="action"),
]


class ProjectInput(CatalogueSchema):
    name: Name
    description: Notes | None = None
    start_on: date | None = None
    end_on: date | None = None
    active: bool = True


class ProjectRead(ProjectInput):
    id: UUID


class CameraInput(CatalogueSchema):
    formats: Formats
    lens_mount: Code | None = None
    fixed_lens: Code | None = None
    notes: Notes | None = None


class EquipmentInput(CatalogueSchema):
    code: Code
    lot_id: UUID | None = None
    product_id: UUID | None = None
    category: EquipmentCategory
    manufacturer: Name
    model: Name
    serial_number: Code | None = None
    acquired_on: date | None = None
    location_id: UUID | None = None
    status: EquipmentStatus = EquipmentStatus.OPERATIONAL
    notes: Notes | None = None
    camera: CameraInput | None = None

    @model_validator(mode="after")
    def camera_extension(self) -> Self:
        if (self.category == EquipmentCategory.CAMERA) != (self.camera is not None):
            raise ValueError("Camera equipment requires a camera format extension.")
        return self


class EquipmentRead(EquipmentInput):
    id: UUID
    loaded_roll_id: UUID | None
    loaded_roll_code: str | None


class ContainerInput(CatalogueSchema):
    code: Code
    kind: ContainerType
    formats: Formats
    capacity: Annotated[int, Field(gt=0, le=1000)]
    location_id: UUID
    light_protection: Protection = Protection.UNKNOWN
    moisture_barrier: Protection = Protection.UNKNOWN
    mechanical_protection: Protection = Protection.UNKNOWN
    protection_notes: Notes | None = None
    active: bool = True

    @model_validator(mode="after")
    def evidence_required(self) -> Self:
        if (
            Protection.VERIFIED
            in (self.light_protection, self.moisture_barrier, self.mechanical_protection)
            and not self.protection_notes
        ):
            raise ValueError("Describe the evidence for verified protection.")
        if self.kind == ContainerType.TRAY and self.capacity != 1:
            raise ValueError("Register a numbered tray position with capacity 1.")
        return self


class Occupant(CatalogueSchema):
    id: UUID
    code: str
    state: RollState


class ContainerRead(ContainerInput):
    id: UUID
    occupants: list[Occupant]


class BinderInput(CatalogueSchema):
    code: Code
    formats: Formats
    location_id: UUID
    notes: Notes | None = None


class BinderRead(BinderInput):
    id: UUID


class SleeveInput(CatalogueSchema):
    binder_id: UUID
    position: Positive
    format: FilmFormat
    product_id: UUID | None = None
    notes: Notes | None = None


class SleeveRead(SleeveInput):
    id: UUID
    binder_code: str
    roll_ids: list[UUID]


class AssignmentRead(CatalogueSchema):
    id: UUID
    camera_id: UUID
    camera_code: str
    loaded_at: Timestamp
    unloaded_at: Timestamp | None
    intended_ei: int
    actual_ei: int | None
    project_id: UUID | None
    project_name: str | None
    notes: str | None


class ExposureRead(CatalogueSchema):
    id: UUID
    assignment_id: UUID | None
    project_id: UUID | None
    ei: int | None
    started_at: Timestamp | None
    ended_at: Timestamp | None
    exposed_frames: int | None
    intention: str | None
    notes: str | None


class StorageRead(CatalogueSchema):
    id: UUID
    location_id: UUID
    location_code: str
    container_id: UUID | None
    container_code: str | None
    placed_at: Timestamp
    removed_at: Timestamp | None


class EventRead(CatalogueSchema):
    id: UUID
    previous_state: RollState | None
    new_state: RollState
    occurred_at: Timestamp
    actor: str
    operation: str
    operation_id: UUID
    notes: str | None


class DevelopmentRead(DevelopmentDetails):
    id: UUID
    notes: str | None


class ArchiveRead(ArchivePosition):
    id: UUID
    binder_code: str
    position: int
    location_id: UUID
    location_code: str
    archived_at: Timestamp


class RollRead(Occupant):
    product_id: UUID
    product_name: str
    film_stock_id: UUID
    stock_name: str
    format: FilmFormat
    lot_id: UUID | None
    emulsion_batch: str | None
    expiration_date: date | None
    acquired_on: date | None
    registered_at: Timestamp
    owner_reference: str | None
    notes: str | None
    priority: int
    exposed_at: Timestamp | None
    location_id: UUID | None
    location_code: str | None
    container_id: UUID | None
    container_code: str | None
    camera_id: UUID | None
    camera_code: str | None
    archived: bool
    available: bool


class RollDetail(RollRead):
    development_batch_ids: list[UUID] = []
    assignments: list[AssignmentRead]
    exposures: list[ExposureRead]
    storage: list[StorageRead]
    events: list[EventRead]
    development: list[DevelopmentRead]
    archive: list[ArchiveRead]


class RollPage(CatalogueSchema):
    items: list[RollRead]
    total: int
    limit: int
    offset: int
