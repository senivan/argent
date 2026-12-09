from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid, CatalogueNotFound
from argent.application.catalogue_schemas import Page
from argent.application.chemical_stock import check_capacity, lot_quantity
from argent.application.chemistry_schemas import (
    ChemicalProductInput,
    ChemicalProductRead,
    Component,
    ContainerInput,
    ContainerRead,
    Ingredient,
    LotDetail,
    LotEvent,
    LotUpdate,
    SubstanceInput,
    SubstanceRead,
    UnpackInput,
    UnpackRead,
)
from argent.application.inventory import Inventory, lock_products, request_digest
from argent.application.inventory_schemas import MovementCreate, ReversalCreate
from argent.domain.catalogue import TrackingPolicy
from argent.domain.chemistry import PACKAGE, ChemicalForm, Measure, PhysicalCondition
from argent.domain.inventory import MovementType
from argent.integrations.catalogue import Product
from argent.integrations.chemistry import (
    ChemicalContainer,
    ChemicalIngredient,
    ChemicalLot,
    ChemicalLotEvent,
    ChemicalProduct,
    ChemicalSubstance,
    ChemicalUnpack,
    KitComponent,
    SubstanceIdentifier,
)
from argent.integrations.inventory import (
    InventoryLot,
    InventoryMovement,
    PurchaseOrderItem,
    StorageLocation,
)
from argent.integrations.solutions import PreparedSolution


def fields(payload, *, exclude=()):
    values = payload.model_dump(exclude=set(exclude))
    for key in ("sds_url", "technical_url", "protection_source_url", "source_url"):
        if values.get(key) is not None:
            values[key] = str(values[key])
    return values


def attrs(record, names, *, exclude=()):
    return {key: getattr(record, key) for key in names if key not in exclude}


class Chemistry:
    def __init__(self, session: Session):
        self.session = session
        self.inventory = Inventory(session)

    def _get(self, model, key):
        record = self.session.get(model, key)
        if record is None:
            raise CatalogueNotFound("Chemistry record not found.")
        return record

    def _page(self, statement, order, limit, offset):
        total = (
            self.session.scalar(sa.select(sa.func.count()).select_from(statement.subquery())) or 0
        )
        return self.session.execute(
            statement.order_by(*order).offset(offset).limit(limit)
        ).all(), total

    def _request_lock(self, key: UUID):
        self.session.execute(
            sa.select(sa.func.pg_advisory_xact_lock(sa.func.hashtextextended(str(key), 4514)))
        )

    def save_substance(self, payload: SubstanceInput, key: UUID | None = None) -> SubstanceRead:
        record = (
            self.session.get(ChemicalSubstance, key, with_for_update=True)
            if key
            else ChemicalSubstance()
        )
        if record is None:
            raise CatalogueNotFound("Chemical substance not found.")
        for name, value in fields(payload, exclude=("identifiers",)).items():
            setattr(record, name, value)
        self.session.add(record)
        self.session.flush()
        self.session.execute(
            sa.delete(SubstanceIdentifier).where(SubstanceIdentifier.substance_id == record.id)
        )
        self.session.add_all(
            SubstanceIdentifier(substance_id=record.id, **item.model_dump())
            for item in payload.identifiers
        )
        self.session.commit()
        return self.substance(record.id)

    def substance(self, key: UUID) -> SubstanceRead:
        record = self._get(ChemicalSubstance, key)
        identifiers = self.session.scalars(
            sa.select(SubstanceIdentifier)
            .where(SubstanceIdentifier.substance_id == key)
            .order_by(SubstanceIdentifier.namespace, SubstanceIdentifier.value)
        ).all()
        return SubstanceRead(
            **attrs(record, SubstanceRead.model_fields, exclude=("identifiers",)),
            identifiers=identifiers,
        )

    def substances(self, q: str | None, limit: int, offset: int) -> Page[SubstanceRead]:
        query = sa.select(ChemicalSubstance.id)
        if q:
            query = query.where(
                sa.or_(
                    ChemicalSubstance.name.icontains(q, autoescape=True),
                    sa.exists(
                        sa.select(SubstanceIdentifier.id).where(
                            SubstanceIdentifier.substance_id == ChemicalSubstance.id,
                            SubstanceIdentifier.value.icontains(q, autoescape=True),
                        )
                    ),
                )
            )
        rows, total = self._page(
            query, [ChemicalSubstance.name, ChemicalSubstance.id], limit, offset
        )
        return Page(
            items=[self.substance(key) for (key,) in rows], total=total, limit=limit, offset=offset
        )

    def _components(self, product_id: UUID) -> list[Component]:
        return [
            Component.model_validate(row)
            for row in self.session.scalars(
                sa.select(KitComponent)
                .where(KitComponent.kit_id == product_id)
                .order_by(KitComponent.label)
            )
        ]

    def product(self, key: UUID) -> ChemicalProductRead:
        record = self._get(ChemicalProduct, key)
        product = self._get(Product, key)
        ingredients = self.session.scalars(
            sa.select(ChemicalIngredient)
            .where(ChemicalIngredient.product_id == key)
            .order_by(ChemicalIngredient.substance_id)
        )
        return ChemicalProductRead(
            **attrs(
                record, ChemicalProductInput.model_fields, exclude=("components", "ingredients")
            ),
            product_id=key,
            product_name=product.name,
            purchasing_unit=product.unit,
            active=product.active,
            ingredients=[Ingredient.model_validate(item) for item in ingredients],
            components=self._components(key),
        )

    def products(self, q: str | None, limit: int, offset: int) -> Page[ChemicalProductRead]:
        query = sa.select(Product.id).join(
            ChemicalProduct, ChemicalProduct.product_id == Product.id
        )
        if q:
            query = query.where(Product.name.icontains(q, autoescape=True))
        rows, total = self._page(query, [Product.name, Product.id], limit, offset)
        return Page(
            items=[self.product(key) for (key,) in rows], total=total, limit=limit, offset=offset
        )

    def save_product(self, key: UUID, payload: ChemicalProductInput) -> ChemicalProductRead:
        locked = lock_products(
            self.session, {key, *(component.product_id for component in payload.components)}
        )
        product = locked[key]
        if product.film is not None or product.tracking_policy != TrackingPolicy.QUANTITY:
            raise CatalogueInvalid("Chemistry requires a quantity-tracked, non-film catalogue SKU.")
        if product.unit not in {*Measure, PACKAGE}:
            raise CatalogueInvalid("Use package, g, kg, mL or L as the catalogue SKU unit.")
        if payload.components and product.unit != PACKAGE:
            raise CatalogueInvalid("A kit's purchasing unit must be package.")
        if payload.supplied_unit and product.unit not in (PACKAGE, payload.supplied_unit):
            raise CatalogueInvalid(
                "A supplied measure must match the SKU unit unless purchased by package."
            )
        for item in payload.components:
            component = locked[item.product_id]
            spec = self.session.get(ChemicalProduct, component.id)
            if (
                component.id == key
                or component.unit != item.unit
                or component.tracking_policy != TrackingPolicy.QUANTITY
                or spec is None
                or spec.form == ChemicalForm.KIT
            ):
                raise CatalogueInvalid(
                    "Each kit component needs a non-kit chemistry SKU with that exact measure."
                )
        record = self.session.get(ChemicalProduct, key)
        if record is not None:
            snapshot = sorted(self._components(key), key=lambda item: item.label)
            changed_package = (record.form, record.supplied_quantity, record.supplied_unit) != (
                payload.form,
                payload.supplied_quantity,
                payload.supplied_unit,
            ) or snapshot != sorted(payload.components, key=lambda item: item.label)
            referenced = self.session.scalar(
                sa.select(
                    sa.exists().where(PurchaseOrderItem.product_id == key)
                    | sa.exists().where(InventoryLot.product_id == key)
                    | sa.exists().where(KitComponent.product_id == key)
                )
            )
            if changed_package and referenced:
                raise CatalogueConflict(
                    "Packaging is fixed once orders, lots or kits reference this product."
                )
        else:
            record = ChemicalProduct(product_id=key)
        for name, value in fields(payload, exclude=("components", "ingredients")).items():
            setattr(record, name, value)
        self.session.add(record)
        self.session.flush()
        self.session.execute(sa.delete(KitComponent).where(KitComponent.kit_id == key))
        self.session.execute(
            sa.delete(ChemicalIngredient).where(ChemicalIngredient.product_id == key)
        )
        self.session.add_all(
            KitComponent(kit_id=key, **item.model_dump()) for item in payload.components
        )
        self.session.add_all(
            ChemicalIngredient(product_id=key, **fields(item)) for item in payload.ingredients
        )
        self.session.commit()
        return self.product(key)

    def _chemical_lot(self, lot_id: UUID) -> InventoryLot:
        lot = self._get(InventoryLot, lot_id)
        self._get(ChemicalProduct, lot.product_id)
        if lot.tracking_policy != TrackingPolicy.QUANTITY or lot.unit not in {*Measure, PACKAGE}:
            raise CatalogueInvalid("This historical lot has an unsupported chemistry stock unit.")
        return lot

    def lot(self, lot_id: UUID) -> LotDetail:
        lot = self._chemical_lot(lot_id)
        meta = self.session.get(ChemicalLot, lot_id)
        spec = self._get(ChemicalProduct, lot.product_id)
        rows, _ = self.inventory.balances(None, None, 1000, 0, lot_id=lot_id)
        unpack = (
            self.session.get(ChemicalUnpack, meta.unpack_id) if meta and meta.unpack_id else None
        )
        container = (
            self.session.get(ChemicalContainer, meta.container_id)
            if meta and meta.container_id
            else None
        )
        events = self.session.scalars(
            sa.select(ChemicalLotEvent)
            .where(ChemicalLotEvent.lot_id == lot_id)
            .order_by(ChemicalLotEvent.occurred_at.desc(), ChemicalLotEvent.id)
        )
        children = self.session.scalars(
            sa.select(ChemicalLot.lot_id)
            .join(ChemicalUnpack, ChemicalUnpack.id == ChemicalLot.unpack_id)
            .where(ChemicalUnpack.parent_lot_id == lot_id)
            .order_by(ChemicalLot.component_label, ChemicalLot.lot_id)
        )
        metadata = (
            attrs(
                meta,
                LotUpdate.model_fields,
                exclude=(
                    "request_id",
                    "actor",
                    "notes",
                    "expiration_date",
                    "manufacturer_lot_code",
                ),
            )
            if meta
            else {}
        )
        return LotDetail(
            **self.inventory.lot(lot_id).model_dump(),
            **metadata,
            notes=meta.notes if meta else None,
            container_code=container.code if container else None,
            unpack_id=unpack.id if unpack else None,
            unpack_reversed=bool(unpack and unpack.reversed_id),
            parent_lot_id=unpack.parent_lot_id if unpack else None,
            component_label=meta.component_label if meta else None,
            prepared_solution=self.session.get(PreparedSolution, lot_id) is not None,
            can_unpack=lot.unit == PACKAGE
            and bool(spec.form == ChemicalForm.KIT or spec.supplied_quantity),
            events=[LotEvent.model_validate(event) for event in events],
            balances=rows,
            components=[self.inventory.lot(child) for child in children],
        )

    def save_lot(self, key: UUID, payload: LotUpdate) -> LotDetail:
        self._request_lock(payload.request_id)
        digest = request_digest("chemical_lot", payload, key)
        previous = self.session.get(ChemicalLotEvent, payload.request_id)
        if previous is not None:
            if previous.digest != digest:
                raise CatalogueConflict("This chemistry request ID was used with different inputs.")
            return self.lot(key)
        lot = self._chemical_lot(key)
        lock_products(self.session, {lot.product_id})
        self.session.refresh(lot)
        if self.session.get(PreparedSolution, key):
            raise CatalogueConflict(
                "Use the prepared solution to record its storage and observations."
            )
        meta = self.session.get(ChemicalLot, lot.id)
        if meta is None:
            meta = ChemicalLot(lot_id=lot.id)
        if meta.unpack_id and self._get(ChemicalUnpack, meta.unpack_id).reversed_id:
            raise CatalogueConflict(
                "This component lot belongs to a reversed package registration."
            )
        if payload.opened_on and payload.opened_on > datetime.now(UTC).date():
            raise CatalogueInvalid("The opening date cannot be in the future.")
        original_container = meta.container_id
        if original_container != payload.container_id:
            container_ids = {key for key in (original_container, payload.container_id) if key}
            containers = {
                item.id: item
                for item in self.session.scalars(
                    sa.select(ChemicalContainer)
                    .where(ChemicalContainer.id.in_(container_ids))
                    .order_by(ChemicalContainer.id)
                    .with_for_update()
                )
            }
            total = lot_quantity(self.session, key)
            if original_container and total:
                raise CatalogueConflict("Empty the current container before releasing it.")
            if payload.container_id:
                if lot.unit == PACKAGE or not total:
                    raise CatalogueInvalid("Only nonempty measured stock can occupy a container.")
                container = containers.get(payload.container_id)
                if container is None or not container.active:
                    raise CatalogueInvalid("Choose an active container.")
                self.inventory.check_destination(
                    self.inventory.lock_locations({container.location_id})[container.location_id]
                )
                if total != lot_quantity(self.session, key, container.location_id):
                    raise CatalogueConflict(
                        "The entire lot must already be at the container's location."
                    )
                if self.session.scalar(
                    sa.select(ChemicalLot.lot_id).where(ChemicalLot.container_id == container.id)
                ):
                    raise CatalogueConflict("This container is already assigned to another lot.")
                check_capacity(container, lot.unit, total)
        action = "metadata"
        if payload.opened_on != meta.opened_on:
            action = (
                "opened" if meta.opened_on is None and payload.opened_on else "opening_corrected"
            )
        elif lot.expiration_date != payload.expiration_date:
            action = (
                "expiration_recorded"
                if lot.expiration_date is None and payload.expiration_date
                else "expiration_corrected"
            )
        elif original_container != payload.container_id:
            action = "container_assigned" if payload.container_id else "container_released"
        if action.endswith("corrected") and not payload.notes:
            raise CatalogueInvalid("Provide a note explaining the date correction.")
        lot.expiration_date = payload.expiration_date
        lot.manufacturer_lot_code = payload.manufacturer_lot_code
        for name, value in fields(
            payload, exclude=("request_id", "actor", "expiration_date", "manufacturer_lot_code")
        ).items():
            setattr(meta, name, value)
        self.session.add(meta)
        self.session.add(
            ChemicalLotEvent(
                id=payload.request_id,
                lot_id=lot.id,
                occurred_at=datetime.now(UTC),
                actor=payload.actor,
                action=action,
                opened_on=payload.opened_on,
                expires_on=payload.expiration_date,
                manufacturer_lot_code=payload.manufacturer_lot_code,
                condition=payload.condition,
                container_id=payload.container_id,
                notes=payload.notes,
                digest=digest,
            )
        )
        self.session.commit()
        return self.lot(key)

    def unpack_result(self, key: UUID) -> UnpackRead:
        record = self._get(ChemicalUnpack, key)
        ids = self.session.scalars(
            sa.select(ChemicalLot.lot_id)
            .where(ChemicalLot.unpack_id == key)
            .order_by(ChemicalLot.component_label, ChemicalLot.lot_id)
        ).all()
        return UnpackRead(
            **attrs(record, UnpackRead.model_fields, exclude=("component_lot_ids",)),
            component_lot_ids=list(ids),
        )

    def unpack(self, lot_id: UUID, payload: UnpackInput) -> UnpackRead:
        self._request_lock(payload.request_id)
        digest = request_digest("unpack", payload, lot_id)
        previous = self.session.get(ChemicalUnpack, payload.request_id)
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict("This chemistry request ID was used with different inputs.")
            return self.unpack_result(previous.id)
        lot = self._chemical_lot(lot_id)
        candidates = set(
            self.session.scalars(
                sa.select(KitComponent.product_id).where(KitComponent.kit_id == lot.product_id)
            )
        )
        locked = lock_products(self.session, {lot.product_id, *candidates})
        self.session.refresh(lot)
        spec = self._get(ChemicalProduct, lot.product_id)
        parts = self._components(lot.product_id)
        if lot.unit != PACKAGE:
            raise CatalogueInvalid("Only package lots can be unpacked.")
        if not parts:
            if spec.supplied_unit is None or spec.supplied_quantity is None:
                raise CatalogueInvalid("Record the documented supplied quantity before unpacking.")
            parts = [
                Component(
                    product_id=lot.product_id,
                    label="Contents",
                    quantity=spec.supplied_quantity,
                    unit=spec.supplied_unit,
                )
            ]
        if any(part.product_id not in locked for part in parts):
            raise CatalogueConflict(
                "Packaging changed. Retry with the updated package specification."
            )
        if len(parts) * payload.package_count > 1000:
            raise CatalogueInvalid("Register a maximum of 1000 physical components per operation.")
        operation = ChemicalUnpack(
            id=payload.request_id,
            parent_lot_id=lot.id,
            package_count=payload.package_count,
            digest=digest,
        )
        self.session.add(operation)
        self.inventory.record_stock_change(
            lot,
            MovementCreate(
                lot_id=lot.id,
                request_id=payload.request_id,
                quantity=payload.package_count,
                unit=PACKAGE,
                kind=MovementType.CONSUMPTION,
                source_id=payload.source_id,
                reason="Register measured contents from purchased packages",
                actor=payload.actor,
                notes=payload.notes,
            ),
            "chemistry_unpack",
            operation.id,
        )
        self.session.flush()
        for package in range(1, payload.package_count + 1):
            for part in parts:
                child = InventoryLot(
                    product_id=part.product_id,
                    acquired_on=lot.acquired_on,
                    unit=part.unit,
                    initial_quantity=part.quantity,
                    tracking_policy=TrackingPolicy.QUANTITY,
                    # The parent purchase retains the unallocated package cost.
                    manufacturer_lot_code=lot.manufacturer_lot_code if len(parts) == 1 else None,
                    expiration_date=lot.expiration_date if len(parts) == 1 else None,
                )
                self.session.add(child)
                self.session.flush()
                self.session.add(
                    ChemicalLot(
                        lot_id=child.id,
                        unpack_id=operation.id,
                        component_label=f"{package} / {part.label}",
                        condition=PhysicalCondition.UNKNOWN,
                    )
                )
                self.inventory.record_stock_change(
                    child,
                    MovementCreate(
                        lot_id=child.id,
                        request_id=payload.request_id,
                        quantity=part.quantity,
                        unit=part.unit,
                        kind=MovementType.ADJUSTMENT,
                        destination_id=payload.source_id,
                        reason="Register physical contents of purchased package",
                        actor=payload.actor,
                        notes=payload.notes,
                    ),
                    "chemistry_unpack",
                    operation.id,
                )
        self.session.commit()
        return self.unpack_result(operation.id)

    def reverse_unpack(self, key: UUID, payload: ReversalCreate) -> UnpackRead:
        self._request_lock(payload.request_id)
        digest = request_digest("reverse_unpack", payload, key)
        operation = self.session.get(ChemicalUnpack, key, with_for_update=True)
        if operation is None:
            raise CatalogueNotFound("Package registration not found.")
        if operation.reversed_id:
            if operation.reversed_id == payload.request_id and operation.reversal_digest == digest:
                return self.unpack_result(key)
            raise CatalogueConflict("This package registration has already been reversed.")
        changes = self.session.scalars(
            sa.select(InventoryMovement)
            .where(
                InventoryMovement.operation_type == "chemistry_unpack",
                InventoryMovement.operation_id == key,
            )
            .order_by((InventoryMovement.lot_id == operation.parent_lot_id), InventoryMovement.id)
        ).all()
        lock_products(self.session, {item.product_id for item in changes})
        for original in changes:
            if original.lot_id != operation.parent_lot_id:
                meta = self._get(ChemicalLot, original.lot_id)
                has_history = self.session.scalar(
                    sa.select(
                        sa.exists().where(
                            InventoryMovement.lot_id == original.lot_id,
                            InventoryMovement.id != original.id,
                        )
                    )
                )
                opened = self.session.scalar(
                    sa.select(
                        sa.exists().where(
                            ChemicalLotEvent.lot_id == original.lot_id,
                            ChemicalLotEvent.opened_on.is_not(None),
                        )
                    )
                )
                if has_history or opened or meta.opened_on or meta.container_id:
                    raise CatalogueConflict(
                        "Only unopened, unmoved and unassigned contents can be reversed."
                    )
            self.inventory.record_reversal(
                original, payload, "chemistry_unpack_reversal", payload.request_id
            )
        operation.reversed_id = payload.request_id
        operation.reversal_digest = digest
        self.session.commit()
        return self.unpack_result(key)

    def container(self, key: UUID) -> ContainerRead:
        record = self._get(ChemicalContainer, key)
        location = self._get(StorageLocation, record.location_id)
        lot = self.session.scalar(
            sa.select(InventoryLot)
            .join(ChemicalLot, ChemicalLot.lot_id == InventoryLot.id)
            .where(ChemicalLot.container_id == key)
        )
        return ContainerRead(
            **attrs(record, ContainerInput.model_fields),
            id=key,
            location_code=location.code,
            lot_id=lot.id if lot else None,
            product_name=self._get(Product, lot.product_id).name if lot else None,
            unit=lot.unit if lot else None,
            quantity=lot_quantity(self.session, lot.id) if lot else None,
        )

    def containers(self, location_id, limit, offset) -> Page[ContainerRead]:
        query = sa.select(ChemicalContainer.id)
        if location_id:
            query = query.where(ChemicalContainer.location_id == location_id)
        rows, total = self._page(
            query, [ChemicalContainer.code, ChemicalContainer.id], limit, offset
        )
        return Page(
            items=[self.container(key) for (key,) in rows], total=total, limit=limit, offset=offset
        )

    def save_container(self, payload: ContainerInput, key: UUID | None = None) -> ContainerRead:
        record = (
            self.session.get(ChemicalContainer, key, with_for_update=True)
            if key
            else ChemicalContainer()
        )
        if record is None:
            raise CatalogueNotFound("Chemical container not found.")
        if key:
            bound = self.session.scalar(
                sa.select(InventoryLot)
                .join(ChemicalLot, ChemicalLot.lot_id == InventoryLot.id)
                .where(ChemicalLot.container_id == key)
            )
            if bound and record.location_id != payload.location_id:
                raise CatalogueConflict(
                    "Use a stock transfer to move a container with registered contents."
                )
        else:
            bound = None
        self.inventory.check_destination(
            self.inventory.lock_locations({payload.location_id})[payload.location_id]
        )
        for name, value in fields(payload).items():
            setattr(record, name, value)
        if bound:
            check_capacity(record, bound.unit, lot_quantity(self.session, bound.id))
        self.session.add(record)
        self.session.commit()
        return self.container(record.id)
