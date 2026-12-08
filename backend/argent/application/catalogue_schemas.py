from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AnyHttpUrl,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    UrlConstraints,
    model_validator,
)

from argent.domain.barcode_reference import ProductSuggestion
from argent.domain.catalogue import (
    Availability,
    FilmFormat,
    FilmType,
    IdentifierType,
    TrackingPolicy,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Slug = Annotated[str, StringConstraints(max_length=120, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
Country = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]
Website = Annotated[
    AnyHttpUrl, UrlConstraints(max_length=2048), PlainSerializer(str, return_type=str)
]
PositiveInt = Annotated[int, Field(ge=1, le=2_147_483_647)]


class CatalogueSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class ManufacturerInput(CatalogueSchema):
    name: Name
    slug: Slug
    country: Country | None = None
    website: Website | None = None
    notes: Notes | None = None
    active: bool = True


class ManufacturerRead(ManufacturerInput):
    id: UUID


class SupplierInput(CatalogueSchema):
    name: Name
    website: Website | None = None
    contact_name: Name | None = None
    contact_email: (
        Annotated[str, StringConstraints(max_length=254, pattern=r"^[^\s@]+@[^\s@]+$")] | None
    ) = None
    contact_phone: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] | None
    ) = None
    country: Country | None = None
    default_currency: Currency | None = None
    notes: Notes | None = None
    active: bool = True


class SupplierRead(SupplierInput):
    id: UUID


class CategoryInput(CatalogueSchema):
    name: Name
    slug: Slug
    parent_id: UUID | None = None


class CategoryRead(CategoryInput):
    id: UUID


class FilmStockInput(CatalogueSchema):
    manufacturer_id: UUID
    commercial_name: Name
    nominal_iso: PositiveInt | None = None
    film_type: FilmType
    nominal_process: Code | None = None
    technical_documentation_url: Website | None = None
    notes: Notes | None = None


class FilmStockRead(FilmStockInput):
    id: UUID


class FilmProductInput(CatalogueSchema):
    film_stock_id: UUID
    format: FilmFormat
    exposure_count: PositiveInt | None = None
    length_mm: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)] | None = None
    package_count: PositiveInt
    packaging_notes: Notes | None = None


class IdentifierInput(CatalogueSchema):
    kind: IdentifierType
    value: Code
    supplier_id: UUID | None = None
    namespace: Slug | None = Field(default=None, max_length=100)


class IdentifierRead(CatalogueSchema):
    id: UUID
    product_id: UUID
    kind: IdentifierType
    value: Code
    namespace: str
    supplier_id: UUID | None
    is_primary: bool


class ProductInput(CatalogueSchema):
    manufacturer_id: UUID | None = None
    category_id: UUID
    name: Name
    manufacturer_sku: Code | None = None
    description: Notes | None = None
    unit: Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")]
    tracking_policy: TrackingPolicy
    active: bool = True
    film: FilmProductInput | None = None


class ProductCreate(ProductInput):
    identifiers: list[IdentifierInput] = Field(default_factory=list, max_length=30)


class ProductSummary(CatalogueSchema):
    id: UUID
    manufacturer_id: UUID | None
    category_id: UUID
    name: Name
    manufacturer_sku: Code | None
    unit: str
    tracking_policy: TrackingPolicy
    active: bool


class ProductRead(ProductInput):
    id: UUID
    identifiers: list[IdentifierRead]


class SupplierProductInput(CatalogueSchema):
    supplier_id: UUID
    product_id: UUID
    supplier_sku: Code | None = None
    product_url: Website | None = None
    last_price: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=4)] | None = None
    currency: Currency | None = None
    availability: Availability | None = None
    observed_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_observation(self) -> Self:
        if (self.last_price is None) != (self.currency is None):
            raise ValueError("Observed price and currency must be provided together.")
        has_observation = self.last_price is not None or self.availability is not None
        if has_observation != (self.observed_at is not None):
            raise ValueError("An observation requires a price or availability and a timestamp.")
        return self


class SupplierProductRead(SupplierProductInput):
    id: UUID


class Page[ReadT: BaseModel](BaseModel):
    items: list[ReadT]
    total: int
    limit: int
    offset: int


class ResolvedBarcode(BaseModel):
    status: Literal["resolved"] = "resolved"
    barcode: str
    kind: IdentifierType
    product: ProductRead


class UnresolvedBarcode(BaseModel):
    status: Literal["unresolved"] = "unresolved"
    barcode: str
    kind: IdentifierType


class SuggestedBarcode(BaseModel):
    status: Literal["suggested"] = "suggested"
    barcode: str
    kind: IdentifierType
    suggestion: ProductSuggestion
