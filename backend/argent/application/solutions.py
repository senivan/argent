from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid, CatalogueNotFound
from argent.application.catalogue_schemas import Page
from argent.application.chemical_stock import check_capacity, lot_quantity
from argent.application.chemistry import attrs
from argent.application.inventory import Inventory, lock_products, request_digest
from argent.application.inventory_schemas import MovementCreate
from argent.application.solution_schemas import (
    Dispose,
    EventRead,
    FormulationInput,
    FormulationRead,
    InputRead,
    Observe,
    Operation,
    PrepareInput,
    PublishedIngredient,
    Replenish,
    ScaleRead,
    SolutionDetail,
    SolutionSummary,
    Transfer,
    Use,
    VersionInput,
    VersionRead,
    VersionSummary,
)
from argent.domain.catalogue import TrackingPolicy
from argent.domain.chemistry import PACKAGE, PhysicalCondition
from argent.domain.inventory import MovementType
from argent.domain.solutions import (
    HOLD_CONDITIONS,
    CapacityBasis,
    SolutionPurpose,
    UseAction,
    scaled_amount,
)
from argent.integrations.catalogue import Product
from argent.integrations.chemistry import ChemicalContainer, ChemicalLot, ChemicalProduct
from argent.integrations.inventory import InventoryLot, StorageLocation
from argent.integrations.solutions import (
    Formulation,
    FormulationIngredient,
    FormulationVersion,
    PreparationInput,
    PreparedSolution,
    SolutionEvent,
)

USES = {UseAction.WITHDRAW, UseAction.ONE_SHOT, UseAction.REUSE}
STOCK_REMOVALS = {
    UseAction.WITHDRAW,
    UseAction.DISPOSE,
    UseAction.INGREDIENT,
    UseAction.REPLENISH,
    UseAction.ONE_SHOT,
}


class Solutions:
    def __init__(self, session: Session):
        self.session = session
        self.inventory = Inventory(session)

    def _get(self, model, key):
        record = self.session.get(model, key)
        if record is None:
            raise CatalogueNotFound("The requested formulation or solution record was not found.")
        return record

    def _request(self, key: UUID):
        self.session.execute(
            sa.select(sa.func.pg_advisory_xact_lock(sa.func.hashtextextended(str(key), 4624)))
        )

    def create_formulation(self, payload: FormulationInput) -> FormulationRead:
        record = Formulation(**payload.model_dump())
        self.session.add(record)
        self.session.commit()
        return FormulationRead(
            **attrs(record, FormulationInput.model_fields), id=record.id, latest_revision=None
        )

    def formulations(self, query: str | None, limit: int, offset: int) -> Page[FormulationRead]:
        latest = (
            sa.select(sa.func.max(FormulationVersion.revision))
            .where(
                FormulationVersion.formulation_id == Formulation.id,
                FormulationVersion.sealed.is_(True),
            )
            .scalar_subquery()
        )
        statement = sa.select(Formulation, latest.label("latest"))
        if query:
            statement = statement.where(Formulation.name.icontains(query, autoescape=True))
        rows, total = self._page(statement, (Formulation.name, Formulation.id), limit, offset)
        return Page(
            items=[
                FormulationRead(
                    id=record.id,
                    latest_revision=revision,
                    **attrs(record, FormulationInput.model_fields),
                )
                for record, revision in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    def formulation(self, key: UUID) -> FormulationRead:
        record = self._get(Formulation, key)
        latest = self.session.scalar(
            sa.select(sa.func.max(FormulationVersion.revision)).where(
                FormulationVersion.formulation_id == key, FormulationVersion.sealed.is_(True)
            )
        )
        return FormulationRead(
            id=record.id, latest_revision=latest, **attrs(record, FormulationInput.model_fields)
        )

    def versions(self, key: UUID, limit: int, offset: int) -> Page[VersionSummary]:
        self._get(Formulation, key)
        query = sa.select(FormulationVersion).where(
            FormulationVersion.formulation_id == key, FormulationVersion.sealed.is_(True)
        )
        rows, total = self._page(query, (FormulationVersion.revision.desc(),), limit, offset)
        return Page(
            items=[VersionSummary.model_validate(record) for (record,) in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    def publish(self, key: UUID, payload: VersionInput) -> VersionRead:
        self._request(payload.request_id)
        digest = request_digest("publish_formulation", payload, key)
        existing = self.session.scalar(
            sa.select(FormulationVersion).where(
                FormulationVersion.publication_id == payload.request_id
            )
        )
        if existing:
            if digest != existing.digest:
                raise CatalogueConflict(
                    "This publication request was already used with different inputs."
                )
            return self.version(existing.id)
        formulation = self.session.get(Formulation, key, with_for_update=True)
        if formulation is None:
            raise CatalogueNotFound("Formulation not found.")
        locked = lock_products(
            self.session,
            {payload.output_product_id, *(step.product_id for step in payload.ingredients)},
        )
        product = locked[payload.output_product_id]
        self._get(ChemicalProduct, product.id)
        if product.unit != payload.target_unit or not product.active:
            raise CatalogueInvalid("Use an active chemical output SKU with the exact final unit.")
        for step in payload.ingredients:
            product = locked[step.product_id]
            spec = self._get(ChemicalProduct, product.id)
            if product.unit != step.unit and (
                product.unit != PACKAGE or spec.supplied_unit != step.unit
            ):
                raise CatalogueInvalid(
                    "Use the ingredient's recorded stock unit or its packaged contents unit."
                )
        latest = (
            self.session.scalar(
                sa.select(sa.func.max(FormulationVersion.revision)).where(
                    FormulationVersion.formulation_id == key
                )
            )
            or 0
        )
        version = FormulationVersion(
            **payload.model_dump(
                exclude={"actor", "request_id", "notes", "sources", "ingredients"}
            ),
            sources=[source.model_dump(mode="json") for source in payload.sources],
            formulation_id=key,
            revision=latest + 1,
            publication_id=payload.request_id,
            digest=digest,
            published_by=payload.actor,
            published_at=datetime.now(UTC),
            sealed=False,
        )
        self.session.add(version)
        self.session.flush()
        self.session.add_all(
            FormulationIngredient(**step.model_dump(), version_id=version.id, position=position)
            for position, step in enumerate(payload.ingredients, start=1)
        )
        self.session.flush()
        version.sealed = True
        self.session.commit()
        return self.version(version.id)

    def _version(self, key: UUID) -> FormulationVersion:
        record = self._get(FormulationVersion, key)
        if not record.sealed:
            raise CatalogueNotFound("Published formulation version not found.")
        return record

    def _steps(self, version_id: UUID) -> list[PublishedIngredient]:
        rows = self.session.execute(
            sa.select(FormulationIngredient, Product.name)
            .join(Product, Product.id == FormulationIngredient.product_id)
            .where(FormulationIngredient.version_id == version_id)
            .order_by(FormulationIngredient.position)
        )
        return [
            PublishedIngredient(
                **attrs(record, PublishedIngredient.model_fields, exclude=("product_name",)),
                product_name=name,
            )
            for record, name in rows
        ]

    def version(self, key: UUID) -> VersionRead:
        record = self._version(key)
        formulation = self._get(Formulation, record.formulation_id)
        product = self._get(Product, record.output_product_id)
        return VersionRead(
            **attrs(
                record,
                VersionRead.model_fields,
                exclude=("formulation_name", "purpose", "output_product_name", "ingredients"),
            ),
            formulation_name=formulation.name,
            purpose=formulation.purpose,
            output_product_name=product.name,
            ingredients=self._steps(key),
        )

    def scale(self, key: UUID, requested: Decimal) -> ScaleRead:
        version = self._version(key)
        ingredients = self._steps(key)
        try:
            for item in ingredients:
                if item.quantity is not None:
                    item.quantity = scaled_amount(item.quantity, version.target_quantity, requested)
        except ValueError as cause:
            raise CatalogueInvalid(str(cause)) from cause
        return ScaleRead(
            requested_quantity=requested, unit=version.target_unit, ingredients=ingredients
        )

    def prepare(self, payload: PrepareInput) -> SolutionDetail:
        self._request(payload.request_id)
        digest = request_digest("prepare_solution", payload, payload.version_id)
        previous = self.session.scalar(
            sa.select(PreparedSolution).where(PreparedSolution.request_id == payload.request_id)
        )
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict(
                    "This preparation request was already used with different inputs."
                )
            return self.detail(previous.lot_id)
        version = self._version(payload.version_id)
        planned = self.scale(version.id, payload.requested_quantity)
        steps = {item.id: item for item in planned.ingredients}
        if {item.ingredient_id for item in payload.ingredients} != set(steps):
            raise CatalogueInvalid(
                "Record actual stock for each formulation ingredient and top-up."
            )
        lines = {(item.ingredient_id, item.lot_id, item.source_id) for item in payload.ingredients}
        if len(lines) != len(payload.ingredients):
            raise CatalogueInvalid(
                "Combine quantities when an ingredient uses the same lot and location twice."
            )
        lots = {
            key: self._get(InventoryLot, key) for key in {row.lot_id for row in payload.ingredients}
        }
        products = lock_products(
            self.session, {version.output_product_id, *(lot.product_id for lot in lots.values())}
        )
        output_product = products[version.output_product_id]
        if not output_product.active or output_product.unit != version.target_unit:
            raise CatalogueConflict(
                "The output SKU is inactive or no longer uses the published unit."
            )
        container = self._empty_container(payload.container_id)
        check_capacity(container, version.target_unit, payload.final_quantity)
        actual_totals: dict[UUID, Decimal] = {}
        for line in payload.ingredients:
            lot = lots[line.lot_id]
            step = steps[line.ingredient_id]
            if (
                step.product_id != lot.product_id
                or step.unit != line.unit
                or lot.unit != line.unit
                or lot.tracking_policy != TrackingPolicy.QUANTITY
            ):
                raise CatalogueInvalid(
                    "Each actual stock lot must match the published ingredient and exact unit."
                )
            actual_totals[step.id] = actual_totals.get(step.id, Decimal(0)) + line.quantity
        deviations = payload.final_quantity != payload.requested_quantity or any(
            step.quantity is not None and actual_totals[step.id] != step.quantity
            for step in steps.values()
        )
        if payload.temperature_c is not None:
            deviations |= any(
                (
                    version.minimum_temperature_c is not None
                    and payload.temperature_c < version.minimum_temperature_c,
                    version.maximum_temperature_c is not None
                    and payload.temperature_c > version.maximum_temperature_c,
                )
            )
        if deviations and not payload.deviations:
            raise CatalogueInvalid(
                "Explain differences from the planned quantities, target or temperature limits."
            )
        at = datetime.now(UTC)
        prepared_at = payload.prepared_at or at
        if prepared_at > at:
            raise CatalogueInvalid("Preparation time cannot be in the future.")
        if payload.expiration_date and payload.expiration_date < prepared_at.date():
            raise CatalogueInvalid("The expiration date cannot precede the preparation date.")
        role = self._get(ChemicalProduct, output_product.id).role
        result = PreparedSolution(
            **payload.model_dump(
                exclude={
                    "ingredients",
                    "actor",
                    "version_id",
                    "prepared_at",
                    "container_id",
                    "expiration_date",
                }
            ),
            version_id=version.id,
            prepared_at=prepared_at,
            recorded_at=at,
            operator=payload.actor,
            digest=digest,
            initial_container_id=container.id,
            initial_location_id=container.location_id,
            role=role,
        )
        output = InventoryLot(
            product_id=output_product.id,
            unit=version.target_unit,
            initial_quantity=payload.final_quantity,
            acquired_on=prepared_at.date(),
            expiration_date=payload.expiration_date,
            tracking_policy=TrackingPolicy.QUANTITY,
        )
        self.session.add(output)
        self.session.flush()
        result.lot_id = output.id
        self.session.add(result)
        self.session.flush()
        for line in payload.ingredients:
            lot = lots[line.lot_id]
            src_solution = self.session.get(PreparedSolution, lot.id)
            prior = self._ready(lot.id) if src_solution else None
            movement = self._move(
                lot,
                payload,
                output.id,
                MovementType.CONSUMPTION,
                line.quantity,
                source=line.source_id,
                reason="Consume formulation ingredient",
            )
            self.session.flush()
            self.session.add(
                PreparationInput(
                    **line.model_dump(), movement_id=movement.id, solution_id=output.id
                )
            )
            if prior:
                meta, bottle, _ = prior
                self._event(
                    uuid4(),
                    lot.id,
                    UseAction.INGREDIENT,
                    payload.actor,
                    notes=payload.notes,
                    quantity=line.quantity,
                    related_lot_id=output.id,
                    from_container_id=bottle.id,
                    from_location_id=bottle.location_id,
                )
                self._release_empty(lot, meta)
        self.session.add(
            ChemicalLot(
                lot_id=output.id, container_id=container.id, condition=PhysicalCondition.UNKNOWN
            )
        )
        self._move(
            output,
            payload,
            output.id,
            MovementType.ADJUSTMENT,
            payload.final_quantity,
            destination=container.location_id,
            reason="Register recorded preparation yield",
        )
        self.session.commit()
        return self.detail(output.id)

    def _move(
        self, lot, payload, operation_id, kind, quantity, *, reason, source=None, destination=None
    ):
        return self.inventory.record_stock_change(
            lot,
            MovementCreate(
                request_id=payload.request_id,
                actor=payload.actor,
                notes=payload.notes,
                lot_id=lot.id,
                kind=kind,
                quantity=quantity,
                unit=lot.unit,
                source_id=source,
                destination_id=destination,
                reason=reason,
            ),
            "solution_workflow",
            operation_id,
        )

    def _empty_container(self, key: UUID) -> ChemicalContainer:
        target = self.session.get(ChemicalContainer, key, with_for_update=True)
        if target is None or not target.active:
            raise CatalogueInvalid("Select an active, unassigned destination container.")
        existing = self.session.scalar(
            sa.select(ChemicalLot.lot_id).where(ChemicalLot.container_id == key)
        )
        if existing is not None:
            raise CatalogueConflict("The destination container already has assigned contents.")
        self.inventory.check_destination(
            self.inventory.lock_locations({target.location_id})[target.location_id]
        )
        return target

    def _ready(self, key: UUID) -> tuple[ChemicalLot, ChemicalContainer, Decimal]:
        meta = self._get(ChemicalLot, key)
        quantity = lot_quantity(self.session, key)
        if meta.container_id is None or quantity <= 0:
            raise CatalogueConflict("This solution has no physical contents available.")
        if meta.condition in HOLD_CONDITIONS:
            raise CatalogueConflict("The solution is on hold. Review its condition first.")
        container = self._get(ChemicalContainer, meta.container_id)
        if not container.active or not self._get(StorageLocation, container.location_id).active:
            raise CatalogueConflict("The solution is in inactive storage.")
        return meta, container, quantity

    def _release_empty(self, lot: InventoryLot, meta: ChemicalLot) -> None:
        if not lot_quantity(self.session, lot.id):
            meta.container_id = None
            self.session.flush()

    def _event(self, key, lot, action, actor, **info):
        self.session.add(
            SolutionEvent(
                id=key,
                lot_id=lot,
                action=action,
                actor=actor,
                occurred_at=datetime.now(UTC),
                **info,
            )
        )

    def operate(self, key: UUID, payload: Operation, *, commit: bool = True) -> SolutionDetail:
        self._request(payload.request_id)
        digest = request_digest("solution_operation", payload, key)
        previous = self.session.get(SolutionEvent, payload.request_id)
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict(
                    "This solution request was already used with different inputs."
                )
            return self.detail(key)
        solution = self._get(PreparedSolution, key)
        lot = self._get(InventoryLot, key)
        replenisher = (
            self._get(InventoryLot, payload.replenisher_lot_id)
            if isinstance(payload, Replenish)
            else None
        )
        lock_products(
            self.session, {lot.product_id, *({replenisher.product_id} if replenisher else set())}
        )
        event = {"notes": payload.notes, "digest": digest}
        meta = self._get(ChemicalLot, key)
        if isinstance(payload, Observe):
            if payload.opened_on is not None:
                if not solution.prepared_at.date() <= payload.opened_on <= datetime.now(UTC).date():
                    raise CatalogueInvalid("Opening must be dated between preparation and today.")
                meta.opened_on = payload.opened_on
            if payload.condition is not None:
                meta.condition = payload.condition
            event.update(opened_on=meta.opened_on, condition=meta.condition, reason=payload.reason)
        else:
            if isinstance(payload, Dispose):
                # Physical disposal is also valid for held stock.
                if not meta.container_id or not lot_quantity(self.session, key):
                    raise CatalogueConflict(
                        "This solution has no physical contents left to dispose of."
                    )
                container = self._get(ChemicalContainer, meta.container_id)
                current = lot_quantity(self.session, key)
            else:
                meta, container, current = self._ready(key)
            event.update(from_container_id=container.id, from_location_id=container.location_id)
            if isinstance(payload, Transfer):
                target = self._empty_container(payload.container_id)
                check_capacity(target, lot.unit, current)
                if target.location_id != container.location_id:
                    meta.container_id = None
                    self.session.flush()
                    self._move(
                        lot,
                        payload,
                        key,
                        MovementType.TRANSFER,
                        current,
                        source=container.location_id,
                        destination=target.location_id,
                        reason="Transfer solution to a different container",
                    )
                meta.container_id = target.id
                event.update(
                    quantity=current, to_container_id=target.id, to_location_id=target.location_id
                )
            elif isinstance(payload, Replenish) and replenisher is not None:
                self._replenish(lot, container, current, replenisher, payload)
                event.update(
                    quantity=payload.quantity,
                    final_quantity=payload.final_quantity,
                    related_lot_id=replenisher.id,
                    reason=payload.reason,
                )
            elif isinstance(payload, (Dispose, Use)):
                amount = payload.quantity
                if isinstance(payload, Use):
                    if (
                        payload.capacity_used is not None
                        and solution.capacity_basis == CapacityBasis.UNKNOWN
                    ):
                        raise CatalogueInvalid(
                            "Capacity accounting requires a documented limit on the preparation."
                        )
                    if payload.action == "one_shot" and amount != current:
                        raise CatalogueInvalid(
                            "One-shot use must account for the entire remaining quantity."
                        )
                    event["capacity_used"] = payload.capacity_used
                if amount is not None:
                    self._move(
                        lot,
                        payload,
                        key,
                        MovementType.DISPOSAL
                        if isinstance(payload, Dispose)
                        else MovementType.CONSUMPTION,
                        amount,
                        source=container.location_id,
                        reason=payload.reason or "Record actual solution use",
                    )
                    self.session.flush()
                    self._release_empty(lot, meta)
                event.update(quantity=amount, reason=payload.reason)
        self._event(payload.request_id, key, UseAction(payload.action), payload.actor, **event)
        if commit:
            self.session.commit()
        else:
            self.session.flush()
        return self.detail(key)

    def _replenish(self, lot, container, current, replenisher, payload):
        source = self._get(PreparedSolution, replenisher.id)
        version = self._version(source.version_id)
        purpose = self._get(Formulation, version.formulation_id).purpose
        if (
            replenisher.id == lot.id
            or purpose != SolutionPurpose.REPLENISHER
            or replenisher.unit != lot.unit
        ):
            raise CatalogueInvalid(
                "Select a different prepared replenisher with the exact same unit."
            )
        source_meta, source_container, _ = self._ready(replenisher.id)
        check_capacity(container, lot.unit, payload.final_quantity)
        self._move(
            replenisher,
            payload,
            payload.request_id,
            MovementType.CONSUMPTION,
            payload.quantity,
            source=source_container.location_id,
            reason="Withdraw recorded replenisher",
        )
        delta = payload.final_quantity - current
        if delta:
            self._move(
                lot,
                payload,
                payload.request_id,
                MovementType.ADJUSTMENT,
                abs(delta),
                destination=container.location_id if delta > 0 else None,
                source=container.location_id if delta < 0 else None,
                reason="Reconcile physical quantity to the recorded replenished amount",
            )
        self.session.flush()
        self._release_empty(replenisher, source_meta)
        self._event(
            uuid4(),
            replenisher.id,
            UseAction.INGREDIENT,
            payload.actor,
            reason=payload.reason,
            quantity=payload.quantity,
            notes=payload.notes,
            from_container_id=source_container.id,
            from_location_id=source_container.location_id,
            related_lot_id=lot.id,
        )

    def _summary(self, solution: PreparedSolution) -> SolutionSummary:
        version = self._version(solution.version_id)
        formulation = self._get(Formulation, version.formulation_id)
        lot = self._get(InventoryLot, solution.lot_id)
        meta = self._get(ChemicalLot, lot.id)
        container = (
            self.session.get(ChemicalContainer, meta.container_id) if meta.container_id else None
        )
        location = self._get(StorageLocation, container.location_id) if container else None
        quantity = lot_quantity(self.session, lot.id)
        return SolutionSummary(
            lot_id=lot.id,
            version_id=version.id,
            formulation_id=formulation.id,
            formulation_name=formulation.name,
            purpose=formulation.purpose,
            unit=lot.unit,
            prepared_at=solution.prepared_at,
            container_code=container.code if container else None,
            location_code=location.code if location else None,
            remaining_quantity=quantity,
            condition=meta.condition,
            available=bool(
                quantity
                and container
                and location
                and location.active
                and container.active
                and meta.condition not in HOLD_CONDITIONS
            ),
        )

    def list(self, limit: int, offset: int, active_only: bool = False) -> Page[SolutionSummary]:
        statement = sa.select(PreparedSolution)
        if active_only:
            statement = statement.join(
                ChemicalLot, ChemicalLot.lot_id == PreparedSolution.lot_id
            ).where(ChemicalLot.container_id.is_not(None))
        rows, total = self._page(
            statement, (PreparedSolution.prepared_at.desc(), PreparedSolution.lot_id), limit, offset
        )
        return Page(
            items=[self._summary(record) for (record,) in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    def detail(self, key: UUID) -> SolutionDetail:
        solution = self._get(PreparedSolution, key)
        summary = self._summary(solution)
        lot = self._get(InventoryLot, key)
        meta = self._get(ChemicalLot, key)
        ingredients = self.session.scalars(
            sa.select(PreparationInput)
            .join(FormulationIngredient, FormulationIngredient.id == PreparationInput.ingredient_id)
            .where(PreparationInput.solution_id == key)
            .order_by(FormulationIngredient.position, PreparationInput.id)
        )
        events = self.session.scalars(
            sa.select(SolutionEvent)
            .where(SolutionEvent.lot_id == key)
            .order_by(SolutionEvent.occurred_at, SolutionEvent.id)
        ).all()
        uses = [event for event in events if event.action in USES]
        total_used = sum((item.capacity_used or Decimal(0) for item in uses), Decimal(0))
        unknown = sum(item.capacity_used is None for item in uses)
        physical_change = any(
            event.action in STOCK_REMOVALS or (event.action == UseAction.REUSE and event.quantity)
            for event in events
        )
        remaining = (
            max(solution.capacity_limit - total_used, Decimal(0))
            if solution.capacity_limit is not None and not unknown and not physical_change
            else None
        )
        extra_fields = tuple(
            SolutionDetail.model_fields.keys() - SolutionSummary.model_fields.keys()
        )
        return SolutionDetail(
            **summary.model_dump(),
            **attrs(
                solution,
                extra_fields,
                exclude=(
                    "opened_on",
                    "expiration_date",
                    "capacity_total_used",
                    "remaining_capacity_estimate",
                    "use_count",
                    "uses_without_capacity_amount",
                    "ingredients",
                    "events",
                ),
            ),
            opened_on=meta.opened_on,
            expiration_date=lot.expiration_date,
            capacity_total_used=total_used,
            use_count=len(uses),
            remaining_capacity_estimate=remaining,
            uses_without_capacity_amount=unknown,
            ingredients=[InputRead.model_validate(item) for item in ingredients],
            events=[EventRead.model_validate(item) for item in events],
        )

    def _page(self, query, ordering, limit, offset):
        total = self.session.scalar(sa.select(sa.func.count()).select_from(query.subquery())) or 0
        return self.session.execute(
            query.order_by(*ordering).limit(limit).offset(offset)
        ).all(), total
