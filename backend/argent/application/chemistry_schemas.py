from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, HttpUrl, StringConstraints, model_validator

from argent.application.catalogue_schemas import CatalogueSchema, Code, Name, Notes
from argent.application.inventory_schemas import BalanceRead, LotRead, Quantity, RequestIdentity
from argent.domain.chemistry import ChemicalForm, Measure, PhysicalCondition, ProcessingRole

IdentifierNamespace = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,39}$")]


class Documentation(CatalogueSchema):
    sds_url: HttpUrl | None = None
    technical_url: HttpUrl | None = None


class Identity(CatalogueSchema):
    namespace: IdentifierNamespace
    value: Code


class SubstanceInput(Documentation):
    name: Name
    formula: Code | None = None
    molar_mass_g_mol: Quantity | None = None
    purity_percent: Annotated[Decimal, Field(gt=0, le=100, decimal_places=6)] | None = None
    hydrate_form: Code | None = None
    identifiers: Annotated[list[Identity], Field(max_length=40)] = Field(default_factory=list)
    notes: Notes | None = None


class SubstanceRead(SubstanceInput):
    id: UUID


class Ingredient(CatalogueSchema):
    substance_id: UUID
    source_url: HttpUrl
    reported_amount: Code | None = None


class Component(CatalogueSchema):
    product_id: UUID
    label: Code
    quantity: Quantity
    unit: Measure


class ChemicalProductInput(Documentation):
    form: ChemicalForm
    role: ProcessingRole
    substance_id: UUID | None = None
    supplied_quantity: Quantity | None = None
    supplied_unit: Measure | None = None
    storage_requirements: Notes | None = None
    notes: Notes | None = None
    ingredients: Annotated[list[Ingredient], Field(max_length=100)] = Field(default_factory=list)
    components: Annotated[list[Component], Field(max_length=20)] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_packaging(self) -> Self:
        if (self.supplied_quantity is None) != (self.supplied_unit is None):
            raise ValueError("Record the supplied quantity and its unit together.")
        if self.form == ChemicalForm.KIT:
            if self.supplied_quantity is not None or len(self.components) < 2:
                raise ValueError(
                    "Describe a kit with at least two individually measured components."
                )
        elif self.components:
            raise ValueError("Separate supplied components apply only to kits.")
        if len({item.label.casefold() for item in self.components}) != len(self.components):
            raise ValueError("Kit component identifiers must be distinct.")
        return self


class ChemicalProductRead(ChemicalProductInput):
    product_id: UUID
    product_name: str
    purchasing_unit: str
    active: bool


class ContainerInput(CatalogueSchema):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    location_id: UUID
    material: Code | None = None
    capacity_ml: Quantity | None = None
    protection: Notes | None = None
    protection_source_url: HttpUrl | None = None
    notes: Notes | None = None
    active: bool = True


class ContainerRead(ContainerInput):
    id: UUID
    location_code: str
    lot_id: UUID | None
    product_name: str | None
    quantity: Decimal | None
    unit: str | None


class LotMetadata(Documentation):
    opened_on: date | None = None
    condition: PhysicalCondition = PhysicalCondition.UNKNOWN
    storage_requirements: Notes | None = None
    concentration_value: Quantity | None = None
    concentration_unit: (
        Literal["g/L", "mol/L", "percent_w/w", "percent_w/v", "percent_v/v"] | None
    ) = None
    container_id: UUID | None = None

    @model_validator(mode="after")
    def check_concentration(self) -> Self:
        if (self.concentration_value is None) != (self.concentration_unit is None):
            raise ValueError("Record the known concentration and its unit together.")
        if self.concentration_unit and self.concentration_unit.startswith("percent_"):
            if self.concentration_value is not None and self.concentration_value > 100:
                raise ValueError("Percentage concentration cannot exceed 100.")
        return self


class LotUpdate(RequestIdentity, LotMetadata):
    manufacturer_lot_code: Code | None = None
    expiration_date: date | None = None


class LotEvent(CatalogueSchema):
    id: UUID
    occurred_at: datetime
    actor: str
    action: str
    opened_on: date | None
    expires_on: date | None
    manufacturer_lot_code: str | None
    condition: PhysicalCondition
    container_id: UUID | None
    notes: str | None


class LotDetail(LotRead, LotMetadata):
    prepared_solution: bool
    container_code: str | None
    parent_lot_id: UUID | None
    unpack_id: UUID | None
    unpack_reversed: bool
    component_label: str | None
    can_unpack: bool
    notes: str | None
    events: list[LotEvent]
    balances: list[BalanceRead]
    components: list[LotRead]


class UnpackInput(RequestIdentity):
    package_count: Annotated[int, Field(ge=1, le=100)]
    source_id: UUID


class UnpackRead(CatalogueSchema):
    id: UUID
    parent_lot_id: UUID
    package_count: int
    reversed_id: UUID | None
    component_lot_ids: list[UUID]
