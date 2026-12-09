from datetime import UTC, date
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, AwareDatetime, Field, HttpUrl, model_validator

from argent.application.catalogue_schemas import CatalogueSchema, Name, Notes
from argent.application.inventory_schemas import NonnegativeQuantity, Quantity, RequestIdentity
from argent.domain.chemistry import VOLUME, Measure, PhysicalCondition
from argent.domain.solutions import (
    CapacityBasis,
    CapacityUnit,
    FormulationMethod,
    SolutionPurpose,
    StepMeasure,
    UseAction,
    volume_ml,
)

Timestamp = Annotated[AwareDatetime, AfterValidator(lambda value: value.astimezone(UTC))]
Temperature = Annotated[Decimal, Field(max_digits=6, decimal_places=2)]


class FormulationInput(CatalogueSchema):
    name: Name
    purpose: SolutionPurpose
    description: Notes | None = None


class FormulationRead(FormulationInput):
    id: UUID
    latest_revision: int | None


class Source(CatalogueSchema):
    citation: Name
    url: HttpUrl | None = None


class IngredientInput(CatalogueSchema):
    product_id: UUID
    measure: StepMeasure = StepMeasure.FIXED
    quantity: Quantity | None = None
    unit: Measure
    instruction: Notes | None = None

    @model_validator(mode="after")
    def validate_measure(self) -> Self:
        if self.measure == StepMeasure.FIXED and self.quantity is None:
            raise ValueError("A fixed ingredient requires a reference quantity.")
        if self.measure == StepMeasure.TOP_UP and (
            self.quantity is not None or self.unit not in VOLUME
        ):
            raise ValueError(
                "A final-volume top-up uses a volume unit and leaves the planned amount blank."
            )
        return self


class VersionInput(RequestIdentity):
    output_product_id: UUID
    target_quantity: Quantity
    target_unit: Measure
    method: FormulationMethod = FormulationMethod.MEASURED
    ratio_first: Quantity | None = None
    ratio_second: Quantity | None = None
    sources: Annotated[list[Source], Field(min_length=1, max_length=20)]
    ingredients: Annotated[list[IngredientInput], Field(min_length=1, max_length=40)]
    preparation_notes: Name | Notes
    revision_notes: Notes | None = None
    constraints: Notes | None = None
    minimum_temperature_c: Temperature | None = None
    maximum_temperature_c: Temperature | None = None

    @model_validator(mode="after")
    def validate_dilution(self) -> Self:
        if not self.preparation_notes or not self.preparation_notes.strip():
            raise ValueError("Record the documented preparation order.")
        if (
            self.minimum_temperature_c is not None
            and self.maximum_temperature_c is not None
            and self.minimum_temperature_c > self.maximum_temperature_c
        ):
            raise ValueError("The temperature limits are reversed.")
        top_up = [step for step in self.ingredients if step.measure == StepMeasure.TOP_UP]
        if len(top_up) > 1 or (top_up and self.target_unit not in VOLUME):
            raise ValueError("A volume target may have at most one unmeasured top-up.")
        if top_up and self.ingredients[-1].measure != StepMeasure.TOP_UP:
            raise ValueError("Place the final-volume top-up last in the preparation order.")
        if self.method not in (FormulationMethod.WATER_RATIO, FormulationMethod.FINAL_RATIO):
            if self.ratio_first is not None or self.ratio_second is not None:
                raise ValueError("Choose a ratio notation before entering ratio parts.")
            return self
        if (
            self.ratio_first is None
            or self.ratio_second is None
            or self.target_unit not in VOLUME
            or len(self.ingredients) != 2
            or any(step.unit not in VOLUME for step in self.ingredients)
        ):
            raise ValueError("A dilution ratio needs two parts and two volume ingredients.")
        concentrate, water = self.ingredients
        if concentrate.quantity is None:
            raise ValueError("The first step must record the concentrate volume.")
        amount = volume_ml(concentrate.quantity, concentrate.unit)
        if self.method == FormulationMethod.FINAL_RATIO:
            if water.measure != StepMeasure.TOP_UP or self.ratio_first >= self.ratio_second:
                raise ValueError(
                    "A concentrate-to-final ratio needs a larger final part and a top-up step."
                )
            other = volume_ml(self.target_quantity, self.target_unit)
        else:
            if water.quantity is None:
                raise ValueError("A concentrate-to-water ratio needs a fixed water quantity.")
            other = volume_ml(water.quantity, water.unit)
        if amount * self.ratio_second != other * self.ratio_first:
            raise ValueError("The documented quantities do not match the declared dilution ratio.")
        return self


class PublishedIngredient(IngredientInput):
    id: UUID
    position: int
    product_name: str


class VersionSummary(CatalogueSchema):
    id: UUID
    formulation_id: UUID
    revision: int
    published_at: Timestamp
    published_by: str
    target_quantity: Decimal
    target_unit: Measure
    revision_notes: str | None


class VersionRead(VersionSummary):
    formulation_name: str
    purpose: SolutionPurpose
    output_product_id: UUID
    output_product_name: str
    method: FormulationMethod
    ratio_first: Decimal | None
    ratio_second: Decimal | None
    sources: list[Source]
    preparation_notes: str
    constraints: str | None
    minimum_temperature_c: Decimal | None
    maximum_temperature_c: Decimal | None
    ingredients: list[PublishedIngredient]


class ScaleInput(CatalogueSchema):
    requested_quantity: Quantity


class ScaleRead(ScaleInput):
    unit: Measure
    ingredients: list[PublishedIngredient]


class ActualIngredient(CatalogueSchema):
    ingredient_id: UUID
    lot_id: UUID
    source_id: UUID
    quantity: Quantity
    unit: Measure


class Capacity(CatalogueSchema):
    capacity_basis: CapacityBasis = CapacityBasis.UNKNOWN
    capacity_unit: CapacityUnit | None = None
    capacity_limit: Quantity | None = None
    capacity_definition: Notes | None = None
    capacity_source: Notes | None = None

    @model_validator(mode="after")
    def scoped_capacity(self) -> Self:
        details = (
            self.capacity_unit,
            self.capacity_limit,
            self.capacity_definition,
            self.capacity_source,
        )
        if self.capacity_basis == CapacityBasis.UNKNOWN:
            if any(value is not None for value in details):
                raise ValueError("Choose a documented capacity basis to record a limit.")
        elif not all(details):
            raise ValueError("A capacity limit requires its unit, definition and source.")
        return self


class PrepareInput(RequestIdentity, Capacity):
    version_id: UUID
    requested_quantity: Quantity
    final_quantity: Quantity
    final_basis: Literal["measured", "reported"]
    prepared_at: Timestamp | None = None
    temperature_c: Temperature | None = None
    container_id: UUID
    ingredients: Annotated[list[ActualIngredient], Field(min_length=1, max_length=100)]
    deviations: Notes | None = None
    expiration_date: date | None = None
    expiration_guidance: Notes | None = None
    expiration_source: Notes | None = None

    @model_validator(mode="after")
    def sourced_expiration(self) -> Self:
        if bool(self.expiration_date or self.expiration_guidance) != bool(self.expiration_source):
            raise ValueError("Record expiration guidance and its source together.")
        return self


class Use(RequestIdentity):
    action: Literal["withdraw", "one_shot", "reuse"]
    quantity: Quantity | None = None
    capacity_used: NonnegativeQuantity | None = None
    reason: Notes | None = None

    @model_validator(mode="after")
    def withdrawal_quantity(self) -> Self:
        if self.action in ("withdraw", "one_shot") and self.quantity is None:
            raise ValueError("Record the actual quantity removed.")
        return self


class Dispose(RequestIdentity):
    action: Literal["dispose"]
    quantity: Quantity
    reason: Name


class Transfer(RequestIdentity):
    action: Literal["transfer"]
    container_id: UUID


class Replenish(RequestIdentity):
    action: Literal["replenish"]
    replenisher_lot_id: UUID
    quantity: Quantity
    final_quantity: Quantity
    reason: Name


class Observe(RequestIdentity):
    action: Literal["observe"]
    opened_on: date | None = None
    condition: PhysicalCondition | None = None
    reason: Name


Operation = Annotated[Use | Dispose | Transfer | Replenish | Observe, Field(discriminator="action")]


class SolutionSummary(CatalogueSchema):
    lot_id: UUID
    version_id: UUID
    formulation_id: UUID
    formulation_name: str
    purpose: SolutionPurpose
    unit: Measure
    prepared_at: Timestamp
    container_code: str | None
    location_code: str | None
    condition: PhysicalCondition
    remaining_quantity: Decimal
    available: bool


class InputRead(ActualIngredient):
    id: UUID
    movement_id: UUID


class EventRead(CatalogueSchema):
    id: UUID
    action: UseAction
    occurred_at: Timestamp
    actor: str
    quantity: Decimal | None
    final_quantity: Decimal | None
    capacity_used: Decimal | None
    related_lot_id: UUID | None
    from_container_id: UUID | None
    to_container_id: UUID | None
    from_location_id: UUID | None
    to_location_id: UUID | None
    opened_on: date | None
    condition: PhysicalCondition | None
    reason: str | None
    notes: str | None


class SolutionDetail(SolutionSummary, Capacity):
    operator: str
    role: str
    requested_quantity: Decimal
    final_quantity: Decimal
    final_basis: str
    initial_container_id: UUID
    initial_location_id: UUID
    temperature_c: Decimal | None
    deviations: str | None
    notes: str | None
    opened_on: date | None
    expiration_date: date | None
    expiration_guidance: str | None
    expiration_source: str | None
    capacity_total_used: Decimal
    remaining_capacity_estimate: Decimal | None
    use_count: int
    uses_without_capacity_amount: int
    ingredients: list[InputRead]
    events: list[EventRead]
