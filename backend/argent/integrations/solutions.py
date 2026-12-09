from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from argent.domain.chemistry import Measure, PhysicalCondition
from argent.domain.solutions import (
    CapacityBasis,
    CapacityUnit,
    FormulationMethod,
    SolutionPurpose,
    StepMeasure,
    UseAction,
)
from argent.integrations.catalogue import enum_column
from argent.integrations.chemistry import reference
from argent.integrations.inventory import QUANTITY
from argent.integrations.postgres import Base

TIMESTAMP = sa.DateTime(timezone=True)


class Formulation(Base):
    __tablename__ = "solution_formulations"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(sa.String(200), unique=True)
    purpose: Mapped[SolutionPurpose] = mapped_column(
        enum_column(SolutionPurpose, "solution_purpose")
    )
    description: Mapped[str | None] = mapped_column(sa.Text)


class FormulationVersion(Base):
    __tablename__ = "solution_formulation_versions"
    __table_args__ = (
        sa.UniqueConstraint("formulation_id", "revision", name="uq_solution_formulation_revision"),
        sa.CheckConstraint("revision > 0 AND target_quantity > 0", name="ck_formulation_target"),
        sa.CheckConstraint(
            "(ratio_first IS NULL) = (ratio_second IS NULL) "
            "AND (ratio_first IS NULL OR (ratio_first > 0 AND ratio_second > 0))",
            name="ck_formulation_ratio",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    publication_id: Mapped[UUID] = mapped_column(unique=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    formulation_id: Mapped[UUID] = mapped_column(reference("solution_formulations"), index=True)
    revision: Mapped[int]
    published_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    published_by: Mapped[str] = mapped_column(sa.String(120))
    sealed: Mapped[bool]
    output_product_id: Mapped[UUID] = mapped_column(reference("chemical_products", "product_id"))
    target_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    target_unit: Mapped[Measure] = mapped_column(enum_column(Measure, "formulation_target_unit"))
    method: Mapped[FormulationMethod] = mapped_column(
        enum_column(FormulationMethod, "formulation_method")
    )
    ratio_first: Mapped[Decimal | None] = mapped_column(QUANTITY)
    ratio_second: Mapped[Decimal | None] = mapped_column(QUANTITY)
    sources: Mapped[list[dict]] = mapped_column(JSONB)
    preparation_notes: Mapped[str] = mapped_column(sa.Text)
    revision_notes: Mapped[str | None] = mapped_column(sa.Text)
    constraints: Mapped[str | None] = mapped_column(sa.Text)
    minimum_temperature_c: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    maximum_temperature_c: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))


class FormulationIngredient(Base):
    __tablename__ = "solution_formulation_ingredients"
    __table_args__ = (
        sa.UniqueConstraint("version_id", "position", name="uq_formulation_step_position"),
        sa.CheckConstraint("position > 0", name="ck_formulation_step_position"),
        sa.CheckConstraint(
            "(measure = 'fixed' AND quantity IS NOT NULL AND quantity > 0) OR "
            "(measure = 'top_up_to_final_volume' AND quantity IS NULL)",
            name="ck_formulation_step_quantity",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    version_id: Mapped[UUID] = mapped_column(reference("solution_formulation_versions"), index=True)
    position: Mapped[int]
    product_id: Mapped[UUID] = mapped_column(reference("chemical_products", "product_id"))
    quantity: Mapped[Decimal | None] = mapped_column(QUANTITY)
    unit: Mapped[Measure] = mapped_column(enum_column(Measure, "formulation_ingredient_unit"))
    measure: Mapped[StepMeasure] = mapped_column(
        enum_column(StepMeasure, "formulation_step_measure")
    )
    instruction: Mapped[str | None] = mapped_column(sa.Text)


class PreparedSolution(Base):
    __tablename__ = "prepared_solutions"
    __table_args__ = (
        sa.CheckConstraint(
            "requested_quantity > 0 AND final_quantity > 0", name="ck_prepared_quantities"
        ),
        sa.CheckConstraint("capacity_limit > 0", name="ck_prepared_capacity_limit"),
        sa.CheckConstraint(
            "(capacity_basis = 'unknown' AND capacity_unit IS NULL AND capacity_limit IS NULL "
            "AND capacity_definition IS NULL AND capacity_source IS NULL) OR "
            "(capacity_basis <> 'unknown' AND capacity_unit IS NOT NULL "
            "AND capacity_limit IS NOT NULL "
            "AND capacity_definition IS NOT NULL AND capacity_source IS NOT NULL)",
            name="ck_prepared_capacity_definition",
        ),
    )
    lot_id: Mapped[UUID] = mapped_column(reference("inventory_lots"), primary_key=True)
    version_id: Mapped[UUID] = mapped_column(reference("solution_formulation_versions"), index=True)
    request_id: Mapped[UUID] = mapped_column(unique=True)
    digest: Mapped[str] = mapped_column(sa.String(64))
    prepared_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    recorded_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    operator: Mapped[str] = mapped_column(sa.String(120))
    requested_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    final_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    final_basis: Mapped[str] = mapped_column(sa.String(12))
    initial_container_id: Mapped[UUID] = mapped_column(reference("chemical_containers"))
    initial_location_id: Mapped[UUID] = mapped_column(reference("storage_locations"))
    temperature_c: Mapped[Decimal | None] = mapped_column(sa.Numeric(6, 2))
    deviations: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)
    role: Mapped[str] = mapped_column(sa.String(32))
    expiration_guidance: Mapped[str | None] = mapped_column(sa.Text)
    expiration_source: Mapped[str | None] = mapped_column(sa.Text)
    capacity_basis: Mapped[CapacityBasis] = mapped_column(
        enum_column(CapacityBasis, "solution_capacity_basis")
    )
    capacity_unit: Mapped[CapacityUnit | None] = mapped_column(
        enum_column(CapacityUnit, "solution_capacity_unit")
    )
    capacity_limit: Mapped[Decimal | None] = mapped_column(QUANTITY)
    capacity_definition: Mapped[str | None] = mapped_column(sa.Text)
    capacity_source: Mapped[str | None] = mapped_column(sa.Text)


class PreparationInput(Base):
    __tablename__ = "solution_preparation_inputs"
    __table_args__ = (
        sa.CheckConstraint("quantity > 0", name="ck_actual_ingredient_quantity"),
        sa.UniqueConstraint(
            "solution_id", "ingredient_id", "lot_id", "source_id", name="uq_actual_ingredient_line"
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    solution_id: Mapped[UUID] = mapped_column(reference("prepared_solutions", "lot_id"), index=True)
    ingredient_id: Mapped[UUID] = mapped_column(reference("solution_formulation_ingredients"))
    lot_id: Mapped[UUID] = mapped_column(reference("inventory_lots"), index=True)
    source_id: Mapped[UUID] = mapped_column(reference("storage_locations"))
    movement_id: Mapped[UUID] = mapped_column(reference("inventory_movements"), unique=True)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit: Mapped[Measure] = mapped_column(enum_column(Measure, "actual_ingredient_unit"))


class SolutionEvent(Base):
    __tablename__ = "solution_events"
    __table_args__ = (
        sa.CheckConstraint("quantity > 0 AND capacity_used >= 0", name="ck_solution_event_amounts"),
        sa.CheckConstraint("final_quantity > 0", name="ck_solution_event_final"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    lot_id: Mapped[UUID] = mapped_column(reference("prepared_solutions", "lot_id"), index=True)
    action: Mapped[UseAction] = mapped_column(enum_column(UseAction, "solution_event_action"))
    digest: Mapped[str | None] = mapped_column(sa.String(64))
    occurred_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    actor: Mapped[str] = mapped_column(sa.String(120))
    quantity: Mapped[Decimal | None] = mapped_column(QUANTITY)
    final_quantity: Mapped[Decimal | None] = mapped_column(QUANTITY)
    capacity_used: Mapped[Decimal | None] = mapped_column(QUANTITY)
    related_lot_id: Mapped[UUID | None] = mapped_column(reference("prepared_solutions", "lot_id"))
    from_container_id: Mapped[UUID | None] = mapped_column(reference("chemical_containers"))
    to_container_id: Mapped[UUID | None] = mapped_column(reference("chemical_containers"))
    from_location_id: Mapped[UUID | None] = mapped_column(reference("storage_locations"))
    to_location_id: Mapped[UUID | None] = mapped_column(reference("storage_locations"))
    opened_on: Mapped[date | None]
    condition: Mapped[PhysicalCondition | None] = mapped_column(
        enum_column(PhysicalCondition, "solution_event_condition")
    )
    reason: Mapped[str | None] = mapped_column(sa.Text)
    notes: Mapped[str | None] = mapped_column(sa.Text)
