import json
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session, lazyload

from argent.application.catalogue import (
    Catalogue,
    CatalogueConflict,
    CatalogueInvalid,
    CatalogueNotFound,
)
from argent.application.chemical_stock import adjust_bound_container, check_package_unit
from argent.application.film_instances import add_lot_rolls
from argent.application.inventory_schemas import (
    BalanceRead,
    LocationInput,
    LotRead,
    LotRegistration,
    MovementCreate,
    MovementRead,
    RequestIdentity,
    ReversalCreate,
)
from argent.domain.catalogue import FilmFormat, TrackingPolicy
from argent.domain.film import RollState
from argent.domain.inventory import MovementType
from argent.domain.solutions import HOLD_CONDITIONS
from argent.integrations.catalogue import FilmProduct, Product
from argent.integrations.chemistry import ChemicalContainer, ChemicalLot, ChemicalProduct
from argent.integrations.film import ContainerOccupancy, Equipment, FilmRoll
from argent.integrations.inventory import (
    InventoryLot,
    InventoryMovement,
    StorageLocation,
    stock_balances,
)
from argent.integrations.solutions import PreparedSolution


def request_digest(operation: str, payload: RequestIdentity, target: UUID | None = None) -> str:
    data = [operation, str(target), payload.model_dump(mode="json", exclude={"request_id"})]
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def check_unit(quantity: Decimal, supplied: str, expected: str, policy: TrackingPolicy) -> None:
    if supplied != expected:
        raise CatalogueInvalid(f"Quantity must use the product unit {expected}.")
    if policy == TrackingPolicy.INDIVIDUAL and quantity != quantity.to_integral_value():
        raise CatalogueInvalid("Individually tracked products require whole units.")


def lock_products(session: Session, ids: set[UUID]) -> dict[UUID, Product]:
    records = session.scalars(
        sa.select(Product)
        .options(lazyload(Product.film), lazyload(Product.identifiers))
        .where(Product.id.in_(ids))
        .order_by(Product.id)
        .with_for_update()
    ).all()
    if len(records) != len(ids):
        raise CatalogueInvalid("A referenced product does not exist.")
    return {record.id: record for record in records}


class Inventory:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.catalogue = Catalogue(session)

    def save_location(
        self, payload: LocationInput, location_id: UUID | None = None
    ) -> StorageLocation:
        self.session.execute(sa.select(sa.func.pg_advisory_xact_lock(651093742)))
        parent_id = payload.parent_id
        while parent_id is not None:
            if parent_id == location_id:
                raise CatalogueInvalid("A storage location cannot be its own ancestor.")
            parent = self.session.get(StorageLocation, parent_id)
            if parent is None:
                raise CatalogueInvalid("The parent storage location does not exist.")
            parent_id = parent.parent_id
        return self.catalogue.save(StorageLocation, payload, location_id)

    def lock_locations(self, ids: set[UUID]) -> dict[UUID, StorageLocation]:
        locations = self.session.scalars(
            sa.select(StorageLocation)
            .where(StorageLocation.id.in_(ids))
            .order_by(StorageLocation.id)
            .with_for_update(read=True)
        ).all()
        if len(locations) != len(ids):
            raise CatalogueInvalid("A referenced storage location does not exist.")
        return {location.id: location for location in locations}

    def register(self, payload: LotRegistration) -> LotRead:
        product = lock_products(self.session, {payload.product_id})[payload.product_id]
        digest = request_digest("registration", payload)
        if movement := self._previous(payload.request_id, digest):
            return self.lot(movement.lot_id)

        if not product.active:
            raise CatalogueConflict("An inactive product cannot be registered as new stock.")
        if product.tracking_policy == TrackingPolicy.NON_INVENTORIED:
            raise CatalogueInvalid("This product is not tracked in inventory.")
        check_unit(payload.quantity, payload.unit, product.unit, product.tracking_policy)
        check_package_unit(self.session, product.id, product.unit, payload.quantity)
        destination = self.lock_locations({payload.destination_id})[payload.destination_id]
        self.check_destination(destination)

        lot = InventoryLot(
            product_id=product.id,
            acquired_on=payload.acquired_on,
            initial_quantity=payload.quantity,
            unit=payload.unit,
            unit_cost=payload.unit_cost,
            currency=payload.currency,
            manufacturer_lot_code=payload.manufacturer_lot_code,
            expiration_date=payload.expiration_date,
            tracking_policy=product.tracking_policy,
        )
        self.session.add(lot)
        self.session.flush()
        self.session.add(
            InventoryMovement(
                product_id=product.id,
                lot_id=lot.id,
                quantity=lot.initial_quantity,
                unit=lot.unit,
                destination_id=destination.id,
                kind=MovementType.ADJUSTMENT,
                occurred_at=datetime.now(UTC),
                operation_type="registration",
                operation_id=lot.id,
                reason="Register previously owned stock",
                notes=payload.notes,
                actor=payload.actor,
                request_id=payload.request_id,
                request_digest=digest,
            )
        )
        add_lot_rolls(
            self.session,
            lot,
            destination.id,
            datetime.now(UTC),
            payload.actor,
            "registration",
            lot.id,
        )
        self.session.commit()
        return self.lot(lot.id)

    def move(self, payload: MovementCreate) -> MovementRead:
        lot = self.catalogue.get(InventoryLot, payload.lot_id)
        lock_products(self.session, {lot.product_id})
        digest = request_digest("movement", payload)
        if previous := self._previous(payload.request_id, digest):
            return self.movement(previous.id)

        movement = self.record_stock_change(
            lot, payload, "stock_movement", payload.request_id, digest
        )
        self.session.commit()
        return self.movement(movement.id)

    def record_stock_change(
        self,
        lot: InventoryLot,
        payload: MovementCreate,
        operation_type: str,
        operation_id: UUID,
        digest: str | None = None,
    ) -> InventoryMovement:
        """Record a validated change inside the caller's product-locked transaction."""
        if operation_type != "solution_workflow" and self.session.get(PreparedSolution, lot.id):
            raise CatalogueConflict("Record this operation on the prepared solution.")
        if lot.tracking_policy == TrackingPolicy.INDIVIDUAL:
            raise CatalogueConflict("This stock is pending individual instance registration.")
        check_unit(payload.quantity, payload.unit, lot.unit, lot.tracking_policy)
        check_package_unit(self.session, lot.product_id, lot.unit, payload.quantity)
        source_id, destination_id = payload.source_id, payload.destination_id
        if not _valid_direction(payload.kind, source_id, destination_id):
            raise CatalogueInvalid(
                "The selected movement has invalid source and destination locations."
            )
        self._check_stock(lot, payload.quantity, source_id, destination_id)

        adjust_bound_container(self.session, lot, payload.quantity, source_id, destination_id)

        movement = InventoryMovement(
            product_id=lot.product_id,
            lot_id=lot.id,
            quantity=payload.quantity,
            unit=lot.unit,
            source_id=source_id,
            destination_id=destination_id,
            kind=payload.kind,
            occurred_at=datetime.now(UTC),
            operation_type=operation_type,
            operation_id=operation_id,
            reason=payload.reason,
            notes=payload.notes,
            actor=payload.actor,
            request_id=payload.request_id if digest is not None else None,
            request_digest=digest,
        )
        self.session.add(movement)
        return movement

    def reverse(self, movement_id: UUID, payload: ReversalCreate) -> MovementRead:
        original = self.catalogue.get(InventoryMovement, movement_id)
        lock_products(self.session, {original.product_id})
        digest = request_digest("reversal", payload, movement_id)
        if previous := self._previous(payload.request_id, digest):
            return self.movement(previous.id)
        if original.operation_type == "solution_workflow":
            raise CatalogueConflict(
                "A solution workflow movement cannot be reversed independently."
            )
        if original.operation_type == "chemistry_unpack":
            raise CatalogueConflict(
                "Reverse this package registration as one operation in Chemistry."
            )
        reversal = self.record_reversal(original, payload, "reversal", original.id, digest)
        self.session.commit()
        return self.movement(reversal.id)

    def record_reversal(
        self,
        original: InventoryMovement,
        payload: ReversalCreate,
        operation_type: str,
        operation_id: UUID,
        digest: str | None = None,
    ) -> InventoryMovement:
        """Append the inverse of a movement inside the caller's product-locked transaction."""
        movement_id = original.id
        if original.kind == MovementType.REVERSAL or self.session.scalar(
            sa.select(InventoryMovement.id).where(InventoryMovement.reverses_id == movement_id)
        ):
            raise CatalogueConflict("This movement cannot be reversed again.")

        lot = self.catalogue.get(InventoryLot, original.lot_id)
        if self.session.scalar(sa.select(FilmRoll.id).where(FilmRoll.lot_id == lot.id).limit(1)):
            raise CatalogueConflict("Correct the individual film records for a materialized lot.")
        if self.session.scalar(sa.select(Equipment.id).where(Equipment.lot_id == lot.id).limit(1)):
            raise CatalogueConflict("This lot has individually registered equipment.")
        self._check_stock(lot, original.quantity, original.destination_id, original.source_id)
        adjust_bound_container(
            self.session, lot, original.quantity, original.destination_id, original.source_id
        )
        reversal = InventoryMovement(
            product_id=original.product_id,
            lot_id=lot.id,
            quantity=original.quantity,
            unit=original.unit,
            source_id=original.destination_id,
            destination_id=original.source_id,
            kind=MovementType.REVERSAL,
            occurred_at=datetime.now(UTC),
            operation_type=operation_type,
            operation_id=operation_id,
            reason=payload.reason,
            notes=payload.notes,
            actor=payload.actor,
            request_id=payload.request_id if digest is not None else None,
            request_digest=digest,
            reverses_id=original.id,
        )
        self.session.add(reversal)
        return reversal

    def _previous(self, request_id: UUID, digest: str) -> InventoryMovement | None:
        existing = self.session.scalar(
            sa.select(InventoryMovement).where(InventoryMovement.request_id == request_id)
        )
        if existing is not None and existing.request_digest != digest:
            raise CatalogueConflict("This request ID was already used with different inputs.")
        return existing

    @staticmethod
    def check_destination(location: StorageLocation) -> None:
        if not location.active:
            raise CatalogueConflict("The destination storage location is inactive.")

    def _check_stock(
        self,
        lot: InventoryLot,
        quantity: Decimal,
        source_id: UUID | None,
        destination_id: UUID | None,
    ) -> None:
        locations = self.lock_locations(
            {key for key in (source_id, destination_id) if key is not None}
        )
        if destination_id is not None:
            self.check_destination(locations[destination_id])
        if source_id is not None:
            available = self.session.scalar(
                sa.select(stock_balances.c.quantity).where(
                    stock_balances.c.lot_id == lot.id, stock_balances.c.location_id == source_id
                )
            )
            if available is None or available < quantity:
                raise CatalogueConflict(
                    "There is insufficient stock in this lot at the source location."
                )

    def balances(
        self,
        product_id: UUID | None,
        location_id: UUID | None,
        limit: int,
        offset: int,
        *,
        lot_id: UUID | None = None,
        chemistry_only: bool = False,
    ) -> tuple[list[BalanceRead], int]:
        materialized = sa.select(FilmRoll.id).where(FilmRoll.lot_id == stock_balances.c.lot_id)
        registered_equipment = (
            sa.select(sa.func.count())
            .select_from(Equipment)
            .where(Equipment.lot_id == stock_balances.c.lot_id)
            .scalar_subquery()
        )
        pending_quantity = stock_balances.c.quantity - registered_equipment
        ledger = sa.select(
            stock_balances.c.product_id,
            stock_balances.c.lot_id,
            stock_balances.c.location_id,
            pending_quantity.label("quantity"),
            sa.literal(False).label("from_rolls"),
        ).where(~materialized.exists(), pending_quantity != 0)
        physical = (
            sa.select(
                FilmRoll.product_id,
                FilmRoll.lot_id,
                ContainerOccupancy.location_id,
                sa.cast(sa.func.count(), sa.Numeric(18, 6)).label("quantity"),
                sa.literal(True).label("from_rolls"),
            )
            .join(ContainerOccupancy, ContainerOccupancy.roll_id == FilmRoll.id)
            .join(StorageLocation, StorageLocation.id == ContainerOccupancy.location_id)
            .where(
                FilmRoll.lot_id.is_not(None),
                FilmRoll.state == RollState.UNEXPOSED,
                ContainerOccupancy.removed_at.is_(None),
                StorageLocation.active.is_(True),
            )
            .group_by(FilmRoll.product_id, FilmRoll.lot_id, ContainerOccupancy.location_id)
        )
        projection = ledger.union_all(physical).subquery()
        statement = (
            sa.select(
                InventoryLot,
                Product.name,
                StorageLocation,
                projection.c.quantity,
                projection.c.from_rolls,
                FilmProduct.format,
                PreparedSolution.lot_id.is_not(None).label("is_prepared"),
                sa.and_(ChemicalContainer.active, ChemicalLot.condition.not_in(HOLD_CONDITIONS)),
            )
            .select_from(projection)
            .join(InventoryLot, InventoryLot.id == projection.c.lot_id)
            .join(Product, Product.id == projection.c.product_id)
            .join(StorageLocation, StorageLocation.id == projection.c.location_id)
            .outerjoin(FilmProduct, FilmProduct.product_id == projection.c.product_id)
            .outerjoin(PreparedSolution, PreparedSolution.lot_id == projection.c.lot_id)
            .outerjoin(ChemicalLot, ChemicalLot.lot_id == PreparedSolution.lot_id)
            .outerjoin(ChemicalContainer, ChemicalContainer.id == ChemicalLot.container_id)
        )
        if product_id is not None:
            statement = statement.where(projection.c.product_id == product_id)
        if location_id is not None:
            statement = statement.where(projection.c.location_id == location_id)
        if lot_id is not None:
            statement = statement.where(projection.c.lot_id == lot_id)
        if chemistry_only:
            statement = statement.join(
                ChemicalProduct, ChemicalProduct.product_id == InventoryLot.product_id
            )
        rows, total = self._page(
            statement, [Product.name, InventoryLot.id, StorageLocation.code], limit, offset
        )
        return [
            BalanceRead(
                **_lot_read(lot, name).model_dump(),
                location_id=location.id,
                location_code=location.code,
                location_name=location.name,
                quantity=quantity,
                balance_unit="roll" if from_rolls else lot.unit,
                roll_film=film_format not in (None, FilmFormat.SHEET),
                pending_individual=not from_rolls
                and lot.tracking_policy == TrackingPolicy.INDIVIDUAL,
                prepared_solution=is_prepared,
                available_quantity=quantity
                if (from_rolls or lot.tracking_policy == TrackingPolicy.QUANTITY)
                and (not is_prepared or (can_use and location.active))
                else Decimal(0),
            )
            for lot, name, location, quantity, from_rolls, film_format, is_prepared, can_use in rows
        ], total

    def lot(self, lot_id: UUID) -> LotRead:
        lot = self.catalogue.get(InventoryLot, lot_id)
        product_name = self.session.scalar(
            sa.select(Product.name).where(Product.id == lot.product_id)
        )
        return _lot_read(lot, product_name)

    def movements(
        self,
        product_id: UUID | None,
        lot_id: UUID | None,
        location_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[list[MovementRead], int]:
        statement = self._movement_query()
        if product_id is not None:
            statement = statement.where(InventoryMovement.product_id == product_id)
        if lot_id is not None:
            statement = statement.where(InventoryMovement.lot_id == lot_id)
        if location_id is not None:
            statement = statement.where(
                sa.or_(
                    InventoryMovement.source_id == location_id,
                    InventoryMovement.destination_id == location_id,
                )
            )
        rows, total = self._page(
            statement, [InventoryMovement.occurred_at.desc(), InventoryMovement.id], limit, offset
        )
        return [_movement_read(*row) for row in rows], total

    def movement(self, movement_id: UUID) -> MovementRead:
        row = self.session.execute(
            self._movement_query().where(InventoryMovement.id == movement_id)
        ).one_or_none()
        if row is None:
            raise CatalogueNotFound("Inventory movement not found.")
        return _movement_read(*row)

    @staticmethod
    def _movement_query():
        reversing = InventoryMovement.__table__.alias("reversing")
        return (
            sa.select(InventoryMovement, Product.name, reversing.c.id)
            .join(Product, Product.id == InventoryMovement.product_id)
            .outerjoin(reversing, reversing.c.reverses_id == InventoryMovement.id)
        )

    def _page(self, statement, ordering: Sequence, limit: int, offset: int):
        total = self.session.scalar(sa.select(sa.func.count()).select_from(statement.subquery()))
        rows = self.session.execute(statement.order_by(*ordering).limit(limit).offset(offset)).all()
        return rows, total or 0


def _lot_read(lot: InventoryLot, name: str | None) -> LotRead:
    return LotRead(
        product_name=name or str(lot.product_id),
        **{field: getattr(lot, field) for field in LotRead.model_fields if field != "product_name"},
    )


def _movement_read(
    movement: InventoryMovement, name: str, reversed_by_id: UUID | None
) -> MovementRead:
    return MovementRead(
        product_name=name,
        reversed_by_id=reversed_by_id,
        **{
            field: getattr(movement, field)
            for field in MovementRead.model_fields
            if field not in {"product_name", "reversed_by_id"}
        },
    )


def _valid_direction(kind: MovementType, source: UUID | None, destination: UUID | None) -> bool:
    if kind == MovementType.TRANSFER:
        return source is not None and destination is not None and source != destination
    if kind == MovementType.ADJUSTMENT:
        return (source is None) != (destination is None)
    return source is not None and destination is None
