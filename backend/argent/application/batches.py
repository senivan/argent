from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4, uuid5

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import CatalogueConflict, CatalogueInvalid
from argent.application.film import Film
from argent.application.inventory import lock_products, request_digest
from argent.application.recipes import Recipes
from argent.application.solution_schemas import Use
from argent.application.solutions import Solutions
from argent.domain.film import EXPOSED, EquipmentCategory, EquipmentStatus
from argent.integrations.batches import BatchEvent, BatchRoll, DevelopmentBatch
from argent.integrations.film import Equipment, FilmRoll
from argent.integrations.inventory import InventoryLot
from argent.integrations.recipes import DevelopmentRecipeVersion


class Batches:
    def __init__(self, session: Session):
        self.session = session
        self.records = Recipes(session)

    def detail(self, key):
        batch = self.records.get(DevelopmentBatch, key)
        version = self.records.get(DevelopmentRecipeVersion, batch.recipe_version_id)
        events = self.session.scalars(
            sa.select(BatchEvent)
            .where(BatchEvent.batch_id == key)
            .order_by(BatchEvent.occurred_at, BatchEvent.id)
        )
        return {
            "id": batch.id,
            "code": batch.code,
            "status": batch.status,
            "plan": batch.plan,
            "recipe": version.content,
            "created_at": batch.created_at,
            "events": [{"id": e.id, "at": e.occurred_at, **e.data} for e in events],
        }

    def create(self, payload):
        digest = request_digest("batch_create", payload, payload.recipe_version_id)
        previous = self.session.scalar(
            sa.select(DevelopmentBatch).where(DevelopmentBatch.request_id == payload.request_id)
        )
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict("Request already used with different batch details.")
            return self.detail(previous.id)
        recipe = self.records.get(DevelopmentRecipeVersion, payload.recipe_version_id)
        if recipe.state != "published":
            raise CatalogueInvalid("Select a published recipe.")
        if len(set(payload.roll_ids)) != len(payload.roll_ids):
            raise CatalogueInvalid("A roll can appear only once.")
        tank = self.records.get(Equipment, payload.tank_id)
        if tank.category != EquipmentCategory.TANK:
            raise CatalogueInvalid("Select development tank equipment.")
        key = uuid4()
        batch = DevelopmentBatch(
            id=key,
            code="DEV-" + key.hex[:12].upper(),
            request_id=payload.request_id,
            digest=digest,
            recipe_version_id=recipe.id,
            tank_id=tank.id,
            status="draft",
            plan=payload.model_dump(mode="json"),
            created_at=datetime.now(UTC),
        )
        if (
            payload.tank_formats or payload.tank_roll_capacity
        ) and not payload.tank_constraint_source:
            raise CatalogueInvalid("Document the source of tank constraints.")
        if payload.tank_roll_capacity and len(payload.roll_ids) > payload.tank_roll_capacity:
            raise CatalogueInvalid("Tank roll capacity exceeded.")
        self.session.add(batch)
        self.session.flush()
        for roll_id in sorted(payload.roll_ids):
            roll = self.session.get(FilmRoll, roll_id, with_for_update=True)
            if roll is None or roll.state not in EXPOSED:
                raise CatalogueInvalid("Select exposed rolls from the development queue.")
            if payload.tank_formats and roll.format not in payload.tank_formats:
                raise CatalogueInvalid(
                    "Film format is unsupported by the documented tank constraints."
                )
            stocks = recipe.content.get("film_stock_ids", [])
            if stocks and str(roll.film_stock_id) not in stocks:
                raise CatalogueInvalid("Roll stock is outside the recipe applicability list.")
            self.session.add(BatchRoll(batch_id=key, roll_id=roll_id, active=True))
        steps = recipe.content["steps"]
        if len({a.step for a in payload.assignments}) != len(payload.assignments):
            raise CatalogueInvalid("Assign at most one solution per step.")
        for assignment in payload.assignments:
            if assignment.step >= len(steps):
                raise CatalogueInvalid("Solution assignment references an unknown step.")
            solution = Solutions(self.session).detail(assignment.solution_id)
            step = steps[assignment.step]
            if step.get("chemical_role") and solution.role != step["chemical_role"]:
                raise CatalogueInvalid(
                    "Solution processing role differs from the recipe requirement."
                )
            if step.get("volume_ml") and assignment.volume_ml < Decimal(step["volume_ml"]):
                raise CatalogueInvalid("Assigned working volume is below the recipe requirement.")
            required = step.get("formulation_version_id")
            if required and str(solution.version_id) != required:
                raise CatalogueInvalid("Solution formulation differs from the required version.")
        self.session.commit()
        return self.detail(key)

    def warnings(self, batch, step_index=None):
        assigned_ids = [UUID(a["solution_id"]) for a in batch.plan["assignments"]]
        products = set(
            self.session.scalars(
                sa.select(InventoryLot.product_id).where(InventoryLot.id.in_(assigned_ids))
            )
        )
        lock_products(self.session, products)
        self.session.get(Equipment, batch.tank_id, with_for_update=True)
        occupied = self.session.scalar(
            sa.select(DevelopmentBatch.id)
            .where(
                DevelopmentBatch.id != batch.id,
                DevelopmentBatch.tank_id == batch.tank_id,
                DevelopmentBatch.status.in_(["planned", "running"]),
            )
            .limit(1)
        )
        if occupied:
            raise CatalogueConflict(
                "The selected tank is assigned to another planned or running batch."
            )
        warnings = [
            "Tank format compatibility and physical capacity require operator verification.",
            "Process compatibility criteria require operator review.",
        ]
        plan = batch.plan
        for assignment in plan["assignments"]:
            other_plans = self.session.scalars(
                sa.select(DevelopmentBatch).where(
                    DevelopmentBatch.id != batch.id,
                    DevelopmentBatch.status.in_(["draft", "planned", "running"]),
                )
            )
            if any(
                any(
                    a["solution_id"] == assignment["solution_id"] for a in other.plan["assignments"]
                )
                for other in other_plans
            ):
                warnings.append("This solution is also planned for another active batch.")

        for key in [plan["tank_id"], *plan["equipment_ids"]]:
            equipment = self.records.get(Equipment, UUID(key))
            if equipment.status != EquipmentStatus.OPERATIONAL:
                raise CatalogueConflict("Selected equipment is unavailable.")
        for assignment in plan["assignments"]:
            if step_index is not None and assignment["step"] != step_index:
                continue
            solution = Solutions(self.session).detail(UUID(assignment["solution_id"]))
            if not solution.available:
                raise CatalogueConflict("Assigned solution is unavailable.")
            volume = Decimal(assignment["volume_ml"])
            remaining = solution.remaining_quantity
            if solution.unit == "L":
                remaining *= 1000
            elif solution.unit != "mL":
                raise CatalogueInvalid("Batch execution requires volume-based solutions.")
            if volume > remaining:
                raise CatalogueConflict("Assigned solution has insufficient physical volume.")
            capacity = solution.remaining_capacity_estimate
            use = assignment["capacity_used"]
            planned_uses = [
                a["capacity_used"]
                for a in plan["assignments"]
                if a["solution_id"] == assignment["solution_id"]
            ]
            expected = (
                sum(Decimal(u) for u in planned_uses)
                if step_index is None and all(u is not None for u in planned_uses)
                else Decimal(use)
                if use is not None
                else None
            )
            if capacity is not None and expected is not None and expected > capacity:
                raise CatalogueConflict("Documented processing capacity would be exceeded.")
            if capacity is None or use is None:
                warnings.append("Processing capacity is unknown for an assigned solution.")
        return warnings

    def act(self, key, payload):
        batch = self.session.get(DevelopmentBatch, key, with_for_update=True)
        if batch is None:
            self.records.get(DevelopmentBatch, key)
        digest = request_digest("batch_action", payload, key)
        previous = self.session.get(BatchEvent, payload.request_id)
        if previous:
            if previous.digest != digest:
                raise CatalogueConflict("Request key already used with different observations.")
            return self.detail(key)
        if batch.status in {"completed", "aborted", "failed"}:
            raise CatalogueConflict("The batch is finalised.")
        history = self.detail(key)
        steps = history["recipe"]["steps"]
        data = payload.model_dump(mode="json")
        at = payload.occurred_at or datetime.now(UTC)
        if at > datetime.now(UTC) or at < batch.created_at:
            raise CatalogueInvalid("Execution time must be between batch creation and now.")
        if history["events"] and at < history["events"][-1]["at"]:
            raise CatalogueInvalid("Execution observations must follow the last recorded event.")
        data["recorded_at"] = datetime.now(UTC).isoformat()
        if payload.action in {"plan", "start"}:
            required = "draft" if payload.action == "plan" else "planned"
            if batch.status != required:
                raise CatalogueConflict("Invalid batch transition.")
            for row in self.session.scalars(sa.select(BatchRoll).where(BatchRoll.batch_id == key)):
                roll = self.session.get(FilmRoll, row.roll_id, with_for_update=True)
                if roll.state not in EXPOSED:
                    raise CatalogueConflict("A batch roll is no longer awaiting development.")
            warnings = self.warnings(batch)
            if warnings and not payload.acknowledge_warnings:
                raise CatalogueInvalid(
                    "Confirm manual review of unknown compatibility and capacity."
                )
            data["warnings"] = warnings
            batch.status = "planned" if payload.action == "plan" else "running"
        elif payload.action in {"step_start", "step_end", "observation"}:
            if batch.status != "running":
                raise CatalogueConflict("Start the batch before recording execution.")
            if payload.step is not None and payload.step >= len(steps):
                raise CatalogueInvalid("Unknown step.")
            starts = {e["step"] for e in history["events"] if e["action"] == "step_start"}
            ends = {e["step"] for e in history["events"] if e["action"] == "step_end"}
            if payload.action == "step_start":
                if payload.step in starts or starts != ends or payload.step != len(ends):
                    raise CatalogueConflict("Start the next unrecorded step.")
                assignment = next(
                    (a for a in batch.plan["assignments"] if a["step"] == payload.step), None
                )
                step = steps[payload.step]
                if (
                    step.get("chemical_role") or step.get("formulation_version_id")
                ) and not assignment:
                    raise CatalogueInvalid("This step requires a physical solution assignment.")
                if assignment:
                    self.warnings(batch, payload.step)
                    solution_id = UUID(assignment["solution_id"])
                    solution = Solutions(self.session).detail(solution_id)
                    quantity = (
                        solution.remaining_quantity if assignment["mode"] == "one_shot" else None
                    )
                    Solutions(self.session).operate(
                        solution_id,
                        Use(
                            request_id=uuid5(payload.request_id, "solution"),
                            action=assignment["mode"],
                            quantity=quantity,
                            capacity_used=assignment["capacity_used"],
                            actor=batch.plan["operator"],
                            notes=f"Batch {batch.code}, step {payload.step + 1}",
                        ),
                        commit=False,
                    )
                    data["solution_id"] = str(solution_id)
            if payload.action == "step_end" and (
                payload.step not in starts or payload.step in ends
            ):
                raise CatalogueConflict("The step is not currently running.")
        else:
            if payload.action == "complete":
                ends = {e["step"] for e in history["events"] if e["action"] == "step_end"}
                if batch.status != "running" or len(ends) != len(steps):
                    raise CatalogueConflict("Record all step completions before finalising.")
                if payload.outcome == "developed":
                    for row in self.session.scalars(
                        sa.select(BatchRoll)
                        .where(BatchRoll.batch_id == key)
                        .order_by(BatchRoll.roll_id)
                    ):
                        Film(self.session).complete_batch(
                            row.roll_id, key, batch.plan["operator"], payload.notes or batch.code
                        )
                batch.status = "completed"
            else:
                batch.status = "aborted" if payload.action == "abort" else "failed"
            self.session.execute(
                sa.update(BatchRoll).where(BatchRoll.batch_id == key).values(active=False)
            )
        self.session.add(
            BatchEvent(
                id=payload.request_id, batch_id=key, digest=digest, occurred_at=at, data=data
            )
        )
        self.session.commit()
        return self.detail(key)
