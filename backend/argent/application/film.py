from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session, aliased

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid, CatalogueNotFound
from argent.application.film_instances import MAX_ROLLS_PER_OPERATION, add_lot_rolls, new_roll
from argent.application.film_schemas import (
    Archive,
    ArchiveRead,
    AssignmentRead,
    Correct,
    Develop,
    DevelopmentRead,
    EventRead,
    ExposureRead,
    FinishShooting,
    LoadCamera,
    LotMaterialization,
    Operation,
    Placement,
    QueueRoll,
    RollDetail,
    RollPage,
    RollRead,
    RollRegistration,
    StorageRead,
    Store,
)
from argent.application.inventory import Inventory, lock_products, request_digest
from argent.domain.catalogue import FilmFormat, TrackingPolicy
from argent.domain.film import EXPOSED, FRESH, TERMINAL, EquipmentStatus, RollState
from argent.integrations.batches import BatchRoll
from argent.integrations.catalogue import FilmProduct, FilmStock, Product
from argent.integrations.film import (
    ArchiveBinder,
    ArchivedNegative,
    ArchiveSleeve,
    Camera,
    CameraAssignment,
    ContainerOccupancy,
    Equipment,
    ExposureRecord,
    ExternalDevelopment,
    FilmLifecycleEvent,
    FilmRequest,
    FilmRoll,
    Project,
    StorageContainer,
)
from argent.integrations.inventory import InventoryLot, StorageLocation, stock_balances


class Film:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.inventory = Inventory(session)

    def _request(
        self, payload, operation: str, target: UUID | None = None
    ) -> tuple[str, list[UUID] | None]:
        digest = request_digest(operation, payload, target)
        self.session.execute(
            sa.select(
                sa.func.pg_advisory_xact_lock(
                    sa.func.hashtextextended(str(payload.request_id), 4413)
                )
            )
        )
        existing = self.session.get(FilmRequest, payload.request_id)
        if existing is not None and existing.digest != digest:
            raise CatalogueConflict("This film request ID was already used with different inputs.")
        return digest, existing.result_ids if existing else None

    def _save_request(self, request_id: UUID, digest: str, ids: list[UUID]) -> None:
        self.session.add(FilmRequest(id=request_id, digest=digest, result_ids=ids))
        self.session.commit()

    def register(self, payload: RollRegistration) -> RollDetail:
        digest, previous = self._request(payload, "register")
        if previous is not None:
            return self.detail(previous[0])
        product = lock_products(self.session, {payload.product_id})[payload.product_id]
        film = self.session.get(FilmProduct, product.id)
        if (
            film is None
            or film.format == FilmFormat.SHEET
            or product.tracking_policy != TrackingPolicy.INDIVIDUAL
        ):
            raise CatalogueInvalid("Select an individually tracked roll-film product.")
        if not product.active:
            raise CatalogueConflict("The film product is inactive.")
        at = datetime.now(UTC)
        if payload.exposed_at is not None and (
            payload.state == RollState.UNEXPOSED or payload.exposed_at > at
        ):
            raise CatalogueInvalid(
                "Use a known exposure time in the past for exposed or partially exposed film."
            )
        roll = new_roll(
            film,
            at,
            **payload.model_dump(
                exclude={"request_id", "actor", "product_id", "placement", "exposure"}
            ),
        )
        self.session.add(roll)
        self.session.flush()
        if payload.exposure:
            exposure = payload.exposure
            if payload.state == RollState.UNEXPOSED or any(
                value is not None and value > at
                for value in (exposure.started_at, exposure.ended_at)
            ):
                raise CatalogueInvalid("Expose the roll before recording past shooting details.")
            if exposure.project_id is not None:
                if self.session.get(Project, exposure.project_id) is None:
                    raise CatalogueInvalid("Select an existing project.")
            self.session.add(ExposureRecord(roll_id=roll.id, **exposure.model_dump()))
            if exposure.ended_at and payload.exposed_at and exposure.ended_at != payload.exposed_at:
                raise CatalogueInvalid("Provide one consistent known end time for the exposure.")
            if exposure.ended_at:
                roll.exposed_at = exposure.ended_at
        if payload.placement:
            self._place(roll, payload.placement, at)
        self._event(roll, None, at, payload.actor, "register", payload.request_id, payload.notes)
        self._save_request(payload.request_id, digest, [roll.id])
        return self.detail(roll.id)

    def materialize(self, lot_id: UUID, payload: LotMaterialization) -> list[UUID]:
        digest, previous = self._request(payload, "materialize", lot_id)
        if previous is not None:
            return previous
        lot = self.session.get(InventoryLot, lot_id)
        if lot is None:
            raise CatalogueNotFound("Inventory lot not found.")
        lock_products(self.session, {lot.product_id})
        if self.session.scalar(sa.select(FilmRoll.id).where(FilmRoll.lot_id == lot_id).limit(1)):
            raise CatalogueConflict("This lot already has physical rolls.")
        film = self.session.get(FilmProduct, lot.product_id)
        if (
            lot.tracking_policy != TrackingPolicy.INDIVIDUAL
            or film is None
            or film.format == FilmFormat.SHEET
        ):
            raise CatalogueInvalid("Only individually tracked roll-film lots can be reconciled.")
        balances = self.session.execute(
            sa.select(stock_balances.c.location_id, stock_balances.c.quantity)
            .where(stock_balances.c.lot_id == lot_id)
            .order_by(stock_balances.c.location_id)
        ).all()
        if not balances or any(
            quantity <= 0 or quantity != int(quantity) for _, quantity in balances
        ):
            raise CatalogueConflict("This lot has no positive whole-package balance to reconcile.")
        if (
            sum(quantity for _, quantity in balances) * payload.rolls_per_package
            > MAX_ROLLS_PER_OPERATION
        ):
            raise CatalogueInvalid("This lot exceeds the 10,000 roll reconciliation limit.")
        for location in self.inventory.lock_locations(
            {location_id for location_id, _ in balances}
        ).values():
            self.inventory.check_destination(location)
        at = datetime.now(UTC)
        ids = []
        for location_id, quantity in balances:
            ids.extend(
                add_lot_rolls(
                    self.session,
                    lot,
                    location_id,
                    at,
                    payload.actor,
                    "materialize",
                    payload.request_id,
                    count=int(quantity) * payload.rolls_per_package,
                    first_position=len(ids) + 1,
                )
            )
        self._save_request(payload.request_id, digest, ids)
        return ids

    def operate(self, roll_id: UUID, payload: Operation) -> RollDetail:
        digest, previous = self._request(payload, payload.action, roll_id)
        if previous is not None:
            return self.detail(roll_id)
        roll = self.session.get(FilmRoll, roll_id, with_for_update=True)
        if roll is None:
            raise CatalogueNotFound("Film roll not found.")
        old = roll.state
        at = datetime.now(UTC)
        note = payload.notes
        match payload:
            case Store():
                self._require(roll, FRESH | EXPOSED | {RollState.DEVELOPED})
                if self._is_archived(roll.id):
                    raise CatalogueConflict("This roll is stored in its archive sleeves.")
                self._place(roll, payload.placement, at, required=True)
            case LoadCamera():
                self._load(roll, payload, at)
            case FinishShooting():
                self._finish(roll, payload, at)
            case QueueRoll():
                self._require(roll, EXPOSED)
                roll.state = RollState.QUEUED
                roll.priority = payload.priority
            case Develop():
                self._require(roll, EXPOSED)
                if payload.developed_on and (
                    payload.developed_on > at.date()
                    or (roll.exposed_at and payload.developed_on < roll.exposed_at.date())
                ):
                    raise CatalogueInvalid(
                        "Development cannot precede known exposure or be dated in the future."
                    )
                if self.session.scalar(
                    sa.select(ExternalDevelopment.id)
                    .where(ExternalDevelopment.roll_id == roll.id)
                    .limit(1)
                ):
                    raise CatalogueConflict("This roll already has a development record.")
                self.session.add(
                    ExternalDevelopment(
                        roll_id=roll.id,
                        **payload.model_dump(exclude={"action", "request_id", "actor"}),
                    )
                )
                self._close_placement(roll.id, at)
                roll.state = RollState.DEVELOPED
            case Archive():
                self._require(roll, {RollState.DEVELOPED})
                self._archive(roll, payload, at)
            case Correct():
                self._correct(roll, payload, at)
                note = f"{payload.reason}\n{note}" if note else payload.reason
        self._event(roll, old, at, payload.actor, payload.action, payload.request_id, note)
        self._save_request(payload.request_id, digest, [roll_id])
        return self.detail(roll_id)

    def complete_batch(self, roll_id: UUID, operation_id: UUID, actor: str, notes: str) -> None:
        roll = self.session.get(FilmRoll, roll_id, with_for_update=True)
        if roll is None:
            raise CatalogueNotFound("Film roll not found.")
        self._require(roll, EXPOSED)
        at = datetime.now(UTC)
        previous = roll.state
        self._close_placement(roll.id, at)
        roll.state = RollState.DEVELOPED
        self._event(roll, previous, at, actor, "development_batch", operation_id, notes)

    @staticmethod
    def _require(roll: FilmRoll, allowed: set[RollState]) -> None:
        if roll.state not in allowed:
            raise CatalogueConflict(
                f"This operation is unavailable for {roll.state.value.replace('_', ' ')} film."
            )

    def _load(self, roll: FilmRoll, payload: LoadCamera, at: datetime) -> None:
        self._require(roll, FRESH)
        camera = self.session.get(Camera, payload.camera_id, with_for_update=True)
        equipment = self.session.get(Equipment, payload.camera_id)
        if camera is None or equipment is None:
            raise CatalogueInvalid("Select a registered camera.")
        if equipment.status != EquipmentStatus.OPERATIONAL:
            raise CatalogueConflict("This camera is not operational.")
        if roll.format not in camera.formats:
            raise CatalogueInvalid("This camera does not support the roll's format.")
        existing = self.session.scalar(
            sa.select(CameraAssignment.id).where(
                CameraAssignment.camera_id == camera.equipment_id,
                CameraAssignment.unloaded_at.is_(None),
            )
        )
        if existing:
            raise CatalogueConflict("This camera already has a loaded roll.")
        if payload.project_id is not None:
            project = self.session.get(Project, payload.project_id, with_for_update={"read": True})
            if project is None or not project.active:
                raise CatalogueInvalid("Select an active project.")
        self._close_placement(roll.id, at)
        self.session.add(
            CameraAssignment(
                roll_id=roll.id,
                camera_id=camera.equipment_id,
                loaded_at=at,
                prior_state=roll.state,
                intended_ei=payload.intended_ei,
                project_id=payload.project_id,
                notes=payload.notes,
            )
        )
        roll.state = RollState.LOADED

    def _finish(self, roll: FilmRoll, payload: FinishShooting, at: datetime) -> None:
        self._require(roll, {RollState.LOADED})
        assignment = self._assignment(roll.id)
        if assignment is None:
            raise CatalogueConflict("No active assignment exists for this roll.")
        new_state = RollState(payload.result)
        if new_state == RollState.UNEXPOSED and (
            assignment.prior_state != RollState.UNEXPOSED
            or any(
                (
                    payload.started_at,
                    payload.ended_at,
                    payload.exposed_frames,
                    payload.actual_ei,
                    payload.intention,
                )
            )
        ):
            raise CatalogueInvalid(
                "Only film with no recorded exposure can be unloaded as unexposed."
            )
        if any(
            t is not None and not assignment.loaded_at <= t <= at
            for t in (payload.started_at, payload.ended_at)
        ) or (payload.started_at and payload.ended_at and payload.started_at > payload.ended_at):
            raise CatalogueInvalid(
                "Shooting times must be ordered and fall within the camera assignment."
            )
        self._place(roll, payload.placement, at, required=True)
        assignment.unloaded_at = at
        assignment.actual_ei = payload.actual_ei
        if new_state != RollState.UNEXPOSED:
            self.session.add(
                ExposureRecord(
                    roll_id=roll.id,
                    assignment_id=assignment.id,
                    project_id=assignment.project_id,
                    ei=payload.actual_ei,
                    started_at=payload.started_at,
                    ended_at=payload.ended_at,
                    exposed_frames=payload.exposed_frames,
                    intention=payload.intention,
                    notes=payload.notes,
                )
            )
            if payload.ended_at:
                roll.exposed_at = payload.ended_at
            elif new_state == RollState.EXPOSED:
                roll.exposed_at = None
        roll.state = new_state

    def _archive(self, roll: FilmRoll, payload: Archive, at: datetime) -> None:
        sleeve_ids = {position.sleeve_id for position in payload.positions}
        if len(sleeve_ids) != len(payload.positions):
            raise CatalogueInvalid("Choose each sleeve once per archival operation.")
        sleeves = self.session.scalars(
            sa.select(ArchiveSleeve)
            .where(ArchiveSleeve.id.in_(sleeve_ids))
            .order_by(ArchiveSleeve.id)
            .with_for_update()
        ).all()
        if len(sleeves) != len(sleeve_ids) or any(
            sleeve.format != roll.format for sleeve in sleeves
        ):
            raise CatalogueInvalid("Select existing sleeves that match this film's format.")
        if self.session.scalar(
            sa.select(ArchivedNegative.id)
            .where(ArchivedNegative.sleeve_id.in_(sleeve_ids))
            .limit(1)
        ):
            raise CatalogueConflict("One or more of these sleeves already contain negatives.")
        binders = [self.session.get(ArchiveBinder, sleeve.binder_id) for sleeve in sleeves]
        for location in self.inventory.lock_locations(
            {binder.location_id for binder in binders}
        ).values():
            self.inventory.check_destination(location)
        self._close_placement(roll.id, at)
        for position in payload.positions:
            self.session.add(
                ArchivedNegative(roll_id=roll.id, archived_at=at, **position.model_dump())
            )

    def _is_archived(self, roll_id: UUID) -> bool:
        return bool(
            self.session.scalar(
                sa.select(ArchivedNegative.id).where(ArchivedNegative.roll_id == roll_id).limit(1)
            )
        )

    def _correct(self, roll: FilmRoll, payload: Correct, at: datetime) -> None:
        if self.session.scalar(
            sa.select(ArchivedNegative.id).where(ArchivedNegative.roll_id == roll.id).limit(1)
        ):
            raise CatalogueConflict("Film with archived negatives cannot be reclassified.")
        if roll.state == RollState.DEVELOPED and payload.state not in TERMINAL:
            raise CatalogueConflict(
                "A development record exists. Use lost or discarded to record its disposition."
            )
        if payload.state in TERMINAL:
            if payload.placement and (
                payload.placement.container_id or payload.placement.location_id
            ):
                raise CatalogueInvalid("Lost or discarded film cannot have a storage destination.")
            assignment = self._assignment(roll.id)
            if assignment:
                assignment.unloaded_at = at
            self._close_placement(roll.id, at)
        elif roll.state == RollState.LOADED:
            raise CatalogueConflict("Unload the film before correcting its exposure state.")
        elif payload.placement:
            self._place(roll, payload.placement, at, required=True)
        if payload.state == RollState.UNEXPOSED:
            if self.session.scalar(
                sa.select(ExposureRecord.id).where(ExposureRecord.roll_id == roll.id).limit(1)
            ):
                raise CatalogueConflict(
                    "A recorded exposure prevents returning this roll to unexposed stock."
                )
            roll.exposed_at = None
        roll.state = payload.state

    def _assignment(self, roll_id: UUID) -> CameraAssignment | None:
        return self.session.scalar(
            sa.select(CameraAssignment).where(
                CameraAssignment.roll_id == roll_id, CameraAssignment.unloaded_at.is_(None)
            )
        )

    def _close_placement(self, roll_id: UUID, at: datetime) -> None:
        old = self.session.scalar(
            sa.select(ContainerOccupancy).where(
                ContainerOccupancy.roll_id == roll_id, ContainerOccupancy.removed_at.is_(None)
            )
        )
        if old:
            if at < old.placed_at:
                raise CatalogueConflict("The current storage interval starts in the future.")
            old.removed_at = at
            self.session.flush()

    def _place(
        self, roll: FilmRoll, placement: Placement, at: datetime, *, required: bool = False
    ) -> None:
        location_id = placement.location_id
        container_id = placement.container_id
        if container_id is not None:
            container = self.session.get(StorageContainer, container_id, with_for_update=True)
            if container is None or roll.format not in container.formats:
                raise CatalogueInvalid(
                    "Select an existing container that supports this film format."
                )
            if not container.active:
                raise CatalogueConflict("The destination container is inactive.")
            used = self.session.scalar(
                sa.select(sa.func.count())
                .select_from(ContainerOccupancy)
                .where(
                    ContainerOccupancy.container_id == container_id,
                    ContainerOccupancy.removed_at.is_(None),
                    ContainerOccupancy.roll_id != roll.id,
                )
            )
            if used >= container.capacity:
                raise CatalogueConflict("The destination container is full.")
            location_id = container.location_id
        if location_id is None:
            if required:
                raise CatalogueInvalid("Select a numbered container or physical location.")
            return
        self.inventory.check_destination(self.inventory.lock_locations({location_id})[location_id])
        self._close_placement(roll.id, at)
        self.session.add(
            ContainerOccupancy(
                roll_id=roll.id,
                location_id=location_id,
                container_id=container_id,
                placed_at=at,
            )
        )

    def _event(self, roll, previous, at, actor, operation, operation_id, notes) -> None:
        self.session.add(
            FilmLifecycleEvent(
                roll_id=roll.id,
                previous_state=previous,
                new_state=roll.state,
                occurred_at=at,
                actor=actor,
                operation=operation,
                operation_id=operation_id,
                notes=notes,
            )
        )

    @staticmethod
    def _rolls_query():
        camera_location = aliased(StorageLocation)
        return (
            sa.select(
                FilmRoll,
                Product.name.label("product_name"),
                FilmStock.commercial_name.label("stock_name"),
                sa.func.coalesce(StorageLocation.id, camera_location.id).label("location_id"),
                sa.func.coalesce(StorageLocation.code, camera_location.code).label("location_code"),
                ContainerOccupancy.container_id,
                StorageContainer.code.label("container_code"),
                CameraAssignment.camera_id,
                Equipment.code.label("camera_code"),
                sa.exists().where(ArchivedNegative.roll_id == FilmRoll.id).label("archived"),
                (
                    sa.and_(FilmRoll.state == RollState.UNEXPOSED, StorageLocation.active.is_(True))
                ).label("available"),
            )
            .join(Product, Product.id == FilmRoll.product_id)
            .join(FilmStock, FilmStock.id == FilmRoll.film_stock_id)
            .outerjoin(
                ContainerOccupancy,
                sa.and_(
                    ContainerOccupancy.roll_id == FilmRoll.id,
                    ContainerOccupancy.removed_at.is_(None),
                ),
            )
            .outerjoin(StorageLocation, StorageLocation.id == ContainerOccupancy.location_id)
            .outerjoin(StorageContainer, StorageContainer.id == ContainerOccupancy.container_id)
            .outerjoin(
                CameraAssignment,
                sa.and_(
                    CameraAssignment.roll_id == FilmRoll.id, CameraAssignment.unloaded_at.is_(None)
                ),
            )
            .outerjoin(Equipment, Equipment.id == CameraAssignment.camera_id)
            .outerjoin(camera_location, camera_location.id == Equipment.location_id)
        )

    @staticmethod
    def _roll_read(row) -> RollRead:
        roll, *details = row
        read_fields = {
            key: getattr(roll, key) for key in RollRead.model_fields if hasattr(roll, key)
        }
        return RollRead(
            **read_fields,
            **dict(
                zip(
                    (
                        "product_name",
                        "stock_name",
                        "location_id",
                        "location_code",
                        "container_id",
                        "container_code",
                        "camera_id",
                        "camera_code",
                        "archived",
                        "available",
                    ),
                    details,
                    strict=True,
                )
            ),
        )

    def rolls(
        self,
        *,
        q,
        state,
        product_id,
        lot_id,
        location_id,
        camera_id,
        compatible_camera_id,
        project_id,
        container_id,
        queue,
        available,
        refrigerator,
        limit,
        offset,
    ) -> RollPage:
        statement = self._rolls_query()
        if q:
            pattern = "%" + q.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
            statement = statement.where(
                sa.or_(
                    *[
                        field.ilike(pattern, escape="!")
                        for field in (
                            FilmRoll.code,
                            Product.name,
                            FilmStock.commercial_name,
                            StorageLocation.code,
                            StorageLocation.name,
                            StorageContainer.code,
                            Equipment.code,
                            Equipment.model,
                        )
                    ],
                    sa.exists(
                        sa.select(CameraAssignment.id)
                        .join(
                            Equipment,
                            Equipment.id == CameraAssignment.camera_id,
                        )
                        .where(
                            CameraAssignment.roll_id == FilmRoll.id,
                            sa.or_(
                                Equipment.code.ilike(pattern, escape="!"),
                                Equipment.model.ilike(pattern, escape="!"),
                            ),
                        )
                        .correlate(FilmRoll)
                    ),
                    sa.exists(
                        sa.select(ExposureRecord.id)
                        .join(Project, Project.id == ExposureRecord.project_id)
                        .where(
                            ExposureRecord.roll_id == FilmRoll.id,
                            Project.name.ilike(pattern, escape="!"),
                        )
                        .correlate(FilmRoll)
                    ),
                    sa.exists(
                        sa.select(CameraAssignment.id)
                        .join(Project, Project.id == CameraAssignment.project_id)
                        .where(
                            CameraAssignment.roll_id == FilmRoll.id,
                            Project.name.ilike(pattern, escape="!"),
                        )
                        .correlate(FilmRoll)
                    ),
                    sa.exists(
                        sa.select(ArchivedNegative.id)
                        .join(ArchiveSleeve, ArchiveSleeve.id == ArchivedNegative.sleeve_id)
                        .join(ArchiveBinder, ArchiveBinder.id == ArchiveSleeve.binder_id)
                        .where(
                            ArchivedNegative.roll_id == FilmRoll.id,
                            ArchiveBinder.code.ilike(pattern, escape="!"),
                        )
                        .correlate(FilmRoll)
                    ),
                )
            )
        for field, value in (
            (FilmRoll.state, state),
            (FilmRoll.product_id, product_id),
            (FilmRoll.lot_id, lot_id),
            (ContainerOccupancy.container_id, container_id),
        ):
            if value is not None:
                statement = statement.where(field == value)
        if compatible_camera_id:
            camera = self.session.get(Camera, compatible_camera_id)
            if camera is None:
                raise CatalogueNotFound("Camera not found.")
            statement = statement.where(FilmRoll.format.in_(camera.formats))
        if camera_id:
            statement = statement.where(
                sa.exists(
                    sa.select(CameraAssignment.id)
                    .where(
                        CameraAssignment.roll_id == FilmRoll.id,
                        CameraAssignment.camera_id == camera_id,
                    )
                    .correlate(FilmRoll)
                )
            )
        if project_id:
            statement = statement.where(
                sa.or_(
                    sa.exists(
                        sa.select(CameraAssignment.id)
                        .where(
                            CameraAssignment.roll_id == FilmRoll.id,
                            CameraAssignment.project_id == project_id,
                        )
                        .correlate(FilmRoll)
                    ),
                    sa.exists(
                        sa.select(ExposureRecord.id)
                        .where(
                            ExposureRecord.roll_id == FilmRoll.id,
                            ExposureRecord.project_id == project_id,
                        )
                        .correlate(FilmRoll)
                    ),
                )
            )
        if location_id or refrigerator:
            anchor = sa.select(StorageLocation.id)
            if location_id:
                anchor = anchor.where(StorageLocation.id == location_id)
            else:
                anchor = anchor.where(
                    sa.func.lower(StorageLocation.location_type).in_(("fridge", "refrigerator"))
                )
            descendants = anchor.cte(recursive=True)
            children = aliased(StorageLocation)
            descendants = descendants.union_all(
                sa.select(children.id).join(descendants, children.parent_id == descendants.c.id)
            )
            statement = statement.where(
                sa.or_(
                    statement.selected_columns.location_id.in_(sa.select(descendants.c.id)),
                    sa.exists(
                        sa.select(ArchivedNegative.id)
                        .join(ArchiveSleeve, ArchiveSleeve.id == ArchivedNegative.sleeve_id)
                        .join(ArchiveBinder, ArchiveBinder.id == ArchiveSleeve.binder_id)
                        .where(
                            ArchivedNegative.roll_id == FilmRoll.id,
                            ArchiveBinder.location_id.in_(sa.select(descendants.c.id)),
                        )
                        .correlate(FilmRoll)
                    )
                    if not refrigerator
                    else sa.false(),
                )
            )
        if queue:
            statement = statement.where(FilmRoll.state.in_(EXPOSED))
        if available:
            statement = statement.where(statement.selected_columns.available)
        order = (
            (
                FilmRoll.priority.desc(),
                FilmRoll.exposed_at.asc().nulls_last(),
                FilmRoll.registered_at,
            )
            if queue
            else (
                FilmRoll.expiration_date.asc().nulls_last(),
                FilmRoll.acquired_on.asc().nulls_last(),
            )
        )
        total = (
            self.session.scalar(sa.select(sa.func.count()).select_from(statement.subquery())) or 0
        )
        rows = self.session.execute(
            statement.order_by(*order, FilmRoll.code).offset(offset).limit(limit)
        )
        return RollPage(
            items=[self._roll_read(row) for row in rows], total=total, limit=limit, offset=offset
        )

    def detail(self, roll_id: UUID) -> RollDetail:
        row = self.session.execute(self._rolls_query().where(FilmRoll.id == roll_id)).one_or_none()
        if row is None:
            raise CatalogueNotFound("Film roll not found.")
        assignments = self.session.execute(
            sa.select(CameraAssignment, Equipment.code, Project.name)
            .join(Equipment, Equipment.id == CameraAssignment.camera_id)
            .outerjoin(Project, Project.id == CameraAssignment.project_id)
            .where(CameraAssignment.roll_id == roll_id)
            .order_by(CameraAssignment.loaded_at, CameraAssignment.id)
        )
        storage = self.session.execute(
            sa.select(ContainerOccupancy, StorageLocation.code, StorageContainer.code)
            .join(StorageLocation, StorageLocation.id == ContainerOccupancy.location_id)
            .outerjoin(StorageContainer, StorageContainer.id == ContainerOccupancy.container_id)
            .where(ContainerOccupancy.roll_id == roll_id)
            .order_by(ContainerOccupancy.placed_at, ContainerOccupancy.id)
        )
        archive = self.session.execute(
            sa.select(
                ArchivedNegative,
                ArchiveBinder.code,
                ArchiveSleeve.position,
                ArchiveBinder.location_id,
                StorageLocation.code,
            )
            .join(ArchiveSleeve, ArchiveSleeve.id == ArchivedNegative.sleeve_id)
            .join(ArchiveBinder, ArchiveBinder.id == ArchiveSleeve.binder_id)
            .join(StorageLocation, StorageLocation.id == ArchiveBinder.location_id)
            .where(ArchivedNegative.roll_id == roll_id)
            .order_by(ArchivedNegative.archived_at, ArchiveBinder.code, ArchiveSleeve.position)
        )

        def list_records(model, schema, order):
            records = self.session.scalars(
                sa.select(model).where(model.roll_id == roll_id).order_by(order, model.id)
            )
            return [schema.model_validate(record) for record in records]

        return RollDetail(
            **self._roll_read(row).model_dump(),
            assignments=[
                AssignmentRead(
                    **{
                        key: getattr(item, key)
                        for key in AssignmentRead.model_fields
                        if key not in ("camera_code", "project_name")
                    },
                    camera_code=camera_code,
                    project_name=project_name,
                )
                for item, camera_code, project_name in assignments
            ],
            exposures=list_records(ExposureRecord, ExposureRead, ExposureRecord.ended_at),
            storage=[
                StorageRead(
                    id=item.id,
                    location_id=item.location_id,
                    location_code=location_code,
                    container_id=item.container_id,
                    container_code=container_code,
                    placed_at=item.placed_at,
                    removed_at=item.removed_at,
                )
                for item, location_code, container_code in storage
            ],
            events=list_records(FilmLifecycleEvent, EventRead, FilmLifecycleEvent.occurred_at),
            development_batch_ids=list(
                self.session.scalars(
                    sa.select(BatchRoll.batch_id).where(BatchRoll.roll_id == roll_id)
                )
            ),
            development=list_records(
                ExternalDevelopment, DevelopmentRead, ExternalDevelopment.developed_on
            ),
            archive=[
                ArchiveRead(
                    **{key: getattr(item, key) for key in ArchivePositionFields},
                    id=item.id,
                    archived_at=item.archived_at,
                    binder_code=code,
                    position=position,
                    location_id=location_id,
                    location_code=location_code,
                )
                for item, code, position, location_id, location_code in archive
            ],
        )


ArchivePositionFields = (
    "sleeve_id",
    "strip_start",
    "strip_end",
    "frame_start",
    "frame_end",
    "notes",
)
