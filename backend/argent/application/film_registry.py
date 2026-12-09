from datetime import UTC, datetime
from typing import TypeVar
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid, CatalogueNotFound
from argent.application.film_schemas import (
    BinderInput,
    BinderRead,
    ContainerInput,
    ContainerRead,
    EquipmentInput,
    EquipmentRead,
    Occupant,
    ProjectInput,
    ProjectRead,
    SleeveInput,
    SleeveRead,
)
from argent.application.inventory import Inventory, lock_products
from argent.domain.catalogue import TrackingPolicy
from argent.integrations.catalogue import FilmProduct
from argent.integrations.film import (
    ArchiveBinder,
    ArchivedNegative,
    ArchiveSleeve,
    Camera,
    CameraAssignment,
    ContainerOccupancy,
    Equipment,
    FilmLifecycleEvent,
    FilmRoll,
    Project,
    StorageContainer,
)
from argent.integrations.inventory import InventoryLot, stock_balances
from argent.integrations.postgres import Base

Record = TypeVar("Record", bound=Base)


class FilmRegistry:
    def __init__(self, session: Session):
        self.session = session
        self.inventory = Inventory(session)

    def _destination(self, key: UUID) -> None:
        self.inventory.check_destination(self.inventory.lock_locations({key})[key])

    def _get(self, model: type[Record], key: UUID) -> Record:
        record = self.session.get(model, key, with_for_update=True)
        if record is None:
            raise CatalogueNotFound("The requested laboratory record does not exist.")
        return record

    def _save(self, model: type[Record], values: dict, key: UUID | None = None) -> Record:
        record = self._get(model, key) if key else model()
        for field, value in values.items():
            setattr(record, field, sorted(value) if isinstance(value, set) else value)
        self.session.add(record)
        return record

    def page(self, table, key, limit: int, offset: int, *filters):
        query = sa.select(table).where(*filters)
        total = self.session.scalar(sa.select(sa.func.count()).select_from(query.subquery())) or 0
        return (
            self.session.scalars(query.order_by(key, table.id).limit(limit).offset(offset)).all(),
            total,
        )

    def project(self, payload: ProjectInput, key: UUID | None = None) -> ProjectRead:
        if payload.start_on and payload.end_on and payload.end_on < payload.start_on:
            raise CatalogueInvalid("Project end date must follow its start date.")
        project = self._save(Project, payload.model_dump(), key)
        self.session.commit()
        return ProjectRead.model_validate(project)

    def equipment(self, payload: EquipmentInput, key: UUID | None = None) -> EquipmentRead:
        camera = self.session.get(Camera, key, with_for_update=True) if key else None
        existing = self._get(Equipment, key) if key else None
        values = payload.model_dump(exclude={"camera"})
        if camera and payload.camera:
            loaded_format = self.session.scalar(
                sa.select(FilmRoll.format)
                .join(CameraAssignment, CameraAssignment.roll_id == FilmRoll.id)
                .where(CameraAssignment.camera_id == key, CameraAssignment.unloaded_at.is_(None))
            )
            if loaded_format and loaded_format not in payload.camera.formats:
                raise CatalogueConflict(
                    "Retain the format of the film currently loaded in this camera."
                )
        if existing and (
            existing.category != payload.category
            or existing.lot_id != payload.lot_id
            or (existing.lot_id and existing.product_id != payload.product_id)
        ):
            raise CatalogueConflict("Equipment category and acquisition provenance are fixed.")
        if payload.location_id:
            self._destination(payload.location_id)
        if payload.lot_id is not None and existing is None:
            if payload.product_id is None:
                raise CatalogueInvalid("Select the product associated with this equipment lot.")
            lock_products(self.session, {payload.product_id})
            lot = self.session.get(InventoryLot, payload.lot_id)
            film = self.session.get(FilmProduct, payload.product_id)
            if (
                lot is None
                or lot.product_id != payload.product_id
                or lot.tracking_policy != TrackingPolicy.INDIVIDUAL
                or film is not None
            ):
                raise CatalogueInvalid(
                    "Select an individually tracked equipment lot for this product."
                )
            total = (
                self.session.scalar(
                    sa.select(sa.func.sum(stock_balances.c.quantity)).where(
                        stock_balances.c.lot_id == lot.id
                    )
                )
                or 0
            )
            used = (
                self.session.scalar(
                    sa.select(sa.func.count())
                    .select_from(Equipment)
                    .where(Equipment.lot_id == lot.id)
                )
                or 0
            )
            if used >= total:
                raise CatalogueConflict("All received units from this lot are registered.")
            values["acquired_on"] = payload.acquired_on or lot.acquired_on
        equipment = self._save(Equipment, values, key)
        self.session.flush()
        if payload.camera:
            self._save(
                Camera,
                {"equipment_id": equipment.id, **payload.camera.model_dump()},
                key if existing else None,
            )
        self.session.commit()
        return self.equipment_read(equipment)

    def equipment_read(self, equipment: Equipment) -> EquipmentRead:
        camera = self.session.get(Camera, equipment.id)
        loaded = self.session.execute(
            sa.select(FilmRoll.id, FilmRoll.code)
            .join(CameraAssignment, CameraAssignment.roll_id == FilmRoll.id)
            .where(
                CameraAssignment.camera_id == equipment.id, CameraAssignment.unloaded_at.is_(None)
            )
        ).one_or_none()
        fields = {"id", "loaded_roll_id", "loaded_roll_code", "camera"}
        return EquipmentRead(
            **{
                key: getattr(equipment, key)
                for key in EquipmentRead.model_fields
                if key not in fields
            },
            id=equipment.id,
            camera=camera,
            loaded_roll_id=loaded[0] if loaded else None,
            loaded_roll_code=loaded[1] if loaded else None,
        )

    def container(self, payload: ContainerInput, key: UUID | None = None) -> ContainerRead:
        if key:
            # Take the same roll-before-container locks as film operations.
            initial_ids = set(
                self.session.scalars(
                    sa.select(ContainerOccupancy.roll_id).where(
                        ContainerOccupancy.container_id == key,
                        ContainerOccupancy.removed_at.is_(None),
                    )
                )
            )
            rolls = {
                roll.id: roll
                for roll in self.session.scalars(
                    sa.select(FilmRoll)
                    .where(FilmRoll.id.in_(initial_ids))
                    .order_by(FilmRoll.id)
                    .with_for_update()
                )
            }
            container = self._get(StorageContainer, key)
            occupied = self.session.scalars(
                sa.select(ContainerOccupancy)
                .where(
                    ContainerOccupancy.container_id == key,
                    ContainerOccupancy.removed_at.is_(None),
                )
                .order_by(ContainerOccupancy.roll_id)
            ).all()
            if any(interval.roll_id not in rolls for interval in occupied):
                raise CatalogueConflict(
                    "The container contents changed. Retry with the current contents."
                )
            if len(occupied) > payload.capacity or any(
                rolls[interval.roll_id].format not in payload.formats for interval in occupied
            ):
                raise CatalogueConflict(
                    "The new capacity or formats conflict with current contents."
                )
            if container.location_id != payload.location_id:
                at = datetime.now(UTC)
                for interval in occupied:
                    interval.removed_at = at
                self.session.flush()
                operation_id = uuid4()
                for interval in occupied:
                    roll = rolls[interval.roll_id]
                    self.session.add(
                        FilmLifecycleEvent(
                            roll_id=roll.id,
                            previous_state=roll.state,
                            new_state=roll.state,
                            occurred_at=at,
                            actor="local-operator",
                            operation="relocate_container",
                            operation_id=operation_id,
                            notes=f"Moved container {container.code}.",
                        )
                    )
                    self.session.add(
                        ContainerOccupancy(
                            roll_id=interval.roll_id,
                            container_id=key,
                            location_id=payload.location_id,
                            placed_at=at,
                        )
                    )
        self._destination(payload.location_id)
        container = self._save(StorageContainer, payload.model_dump(), key)
        self.session.commit()
        return self.container_read(container)

    def container_read(self, container: StorageContainer) -> ContainerRead:
        rolls = self.session.scalars(
            sa.select(FilmRoll)
            .join(ContainerOccupancy, ContainerOccupancy.roll_id == FilmRoll.id)
            .where(
                ContainerOccupancy.container_id == container.id,
                ContainerOccupancy.removed_at.is_(None),
            )
            .order_by(FilmRoll.code)
        )
        return ContainerRead(
            **{key: getattr(container, key) for key in ContainerInput.model_fields},
            id=container.id,
            occupants=[Occupant.model_validate(roll) for roll in rolls],
        )

    def binder(self, payload: BinderInput) -> BinderRead:
        self._destination(payload.location_id)
        binder = self._save(ArchiveBinder, payload.model_dump())
        self.session.commit()
        return BinderRead.model_validate(binder)

    def sleeve(self, payload: SleeveInput) -> SleeveRead:
        binder = self._get(ArchiveBinder, payload.binder_id)
        if payload.format not in binder.formats:
            raise CatalogueInvalid("The sleeve format is not supported by this binder.")
        sleeve = self._save(ArchiveSleeve, payload.model_dump())
        self.session.commit()
        return self.sleeve_read(sleeve)

    def sleeve_read(self, sleeve: ArchiveSleeve) -> SleeveRead:
        binder = self.session.get(ArchiveBinder, sleeve.binder_id)
        roll_ids = self.session.scalars(
            sa.select(ArchivedNegative.roll_id).where(ArchivedNegative.sleeve_id == sleeve.id)
        ).all()
        return SleeveRead(
            **{key: getattr(sleeve, key) for key in SleeveInput.model_fields},
            id=sleeve.id,
            binder_code=binder.code,
            roll_ids=list(roll_ids),
        )
