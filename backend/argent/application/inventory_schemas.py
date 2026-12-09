from datetime import date
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, StringConstraints, model_validator

from argent.application.catalogue_schemas import CatalogueSchema, Code, Currency, Name, Notes
from argent.domain.catalogue import TrackingPolicy
from argent.domain.inventory import MovementType, OrderStatus, PaymentStatus

Quantity = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=6)]
NonnegativeQuantity = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=6)]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=4)]
Unit = Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")]
LocationCode = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]


class LocationInput(CatalogueSchema):
    code: LocationCode
    name: Name
    parent_id: UUID | None = None
    location_type: LocationCode
    notes: Notes | None = None
    active: bool = True


class LocationRead(LocationInput):
    id: UUID


class OrderLineInput(CatalogueSchema):
    product_id: UUID
    ordered_quantity: Quantity
    unit_price: Money
    unit_discount: Money = Decimal(0)
    notes: Notes | None = None

    @model_validator(mode="after")
    def check_discount(self) -> Self:
        if self.unit_discount > self.unit_price:
            raise ValueError("Unit discount cannot exceed the agreed unit price.")
        return self


class OrderInput(CatalogueSchema):
    reference: Code | None = None
    supplier_id: UUID
    external_reference: Code | None = None
    order_date: date
    expected_delivery_date: date | None = None
    currency: Currency
    shipping_cost: Money = Decimal(0)
    discount: Money = Decimal(0)
    other_charges: Money = Decimal(0)
    notes: Notes | None = None

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if (
            self.expected_delivery_date is not None
            and self.expected_delivery_date < self.order_date
        ):
            raise ValueError("Expected delivery cannot precede the order date.")
        return self


class OrderCreate(OrderInput):
    items: list[OrderLineInput] = Field(min_length=1, max_length=100)


class PaymentUpdate(CatalogueSchema):
    payment_status: PaymentStatus


class LineCancellation(CatalogueSchema):
    cancelled_quantity: NonnegativeQuantity


class OrderLineRead(OrderLineInput):
    id: UUID
    product_name: str
    category_id: UUID
    unit: str
    tracking_policy: TrackingPolicy
    cancelled_quantity: Decimal
    received_quantity: Decimal
    accepted_quantity: Decimal
    rejected_quantity: Decimal
    outstanding_quantity: Decimal


class ReceiptLineInput(CatalogueSchema):
    order_item_id: UUID
    unit: Unit
    received_quantity: Quantity
    accepted_quantity: NonnegativeQuantity
    rejected_quantity: NonnegativeQuantity = Decimal(0)
    manufacturer_lot_code: Code | None = None
    expiration_date: date | None = None
    destination_id: UUID | None = None

    @model_validator(mode="after")
    def check_quantities(self) -> Self:
        if self.accepted_quantity + self.rejected_quantity != self.received_quantity:
            raise ValueError("Accepted and rejected quantities must add up to the delivery.")
        return self


class RequestIdentity(CatalogueSchema):
    request_id: UUID
    actor: Code = "local-operator"
    notes: Notes | None = None


class ReceiptCreate(RequestIdentity):
    received_at: AwareDatetime | None = None
    items: list[ReceiptLineInput] = Field(min_length=1, max_length=100)


class ReceiptLineRead(CatalogueSchema):
    film_roll_count: int = 0
    chemical_stock: bool = False
    id: UUID
    order_item_id: UUID
    received_quantity: Decimal
    accepted_quantity: Decimal
    rejected_quantity: Decimal
    manufacturer_lot_code: str | None
    expiration_date: date | None
    destination_id: UUID | None
    lot_id: UUID | None


class ReceiptRead(CatalogueSchema):
    id: UUID
    order_id: UUID
    request_id: UUID
    received_at: AwareDatetime
    actor: str
    notes: str | None
    items: list[ReceiptLineRead]


class OrderSummary(OrderInput):
    id: UUID
    reference: str
    supplier_name: str
    status: OrderStatus
    payment_status: PaymentStatus


class OrderRead(OrderSummary):
    goods_total: Decimal
    order_total: Decimal
    items: list[OrderLineRead]
    receipts: list[ReceiptRead]


class LotRegistration(RequestIdentity):
    product_id: UUID
    destination_id: UUID
    quantity: Quantity
    unit: Unit
    acquired_on: date
    unit_cost: Money | None = None
    currency: Currency | None = None
    manufacturer_lot_code: Code | None = None
    expiration_date: date | None = None

    @model_validator(mode="after")
    def check_cost_basis(self) -> Self:
        if (self.unit_cost is None) != (self.currency is None):
            raise ValueError("Acquisition unit cost and currency must be provided together.")
        return self


class MovementCreate(RequestIdentity):
    lot_id: UUID
    kind: Literal[
        MovementType.TRANSFER,
        MovementType.CONSUMPTION,
        MovementType.DISPOSAL,
        MovementType.ADJUSTMENT,
    ]
    quantity: Quantity
    unit: Unit
    source_id: UUID | None = None
    destination_id: UUID | None = None
    reason: Name


class ReversalCreate(RequestIdentity):
    reason: Name


class MovementRead(CatalogueSchema):
    id: UUID
    product_id: UUID
    product_name: str
    lot_id: UUID
    quantity: Decimal
    unit: str
    source_id: UUID | None
    destination_id: UUID | None
    kind: MovementType
    occurred_at: AwareDatetime
    operation_type: str
    operation_id: UUID
    reason: str
    notes: str | None
    actor: str
    reverses_id: UUID | None
    reversed_by_id: UUID | None = None


class LotRead(CatalogueSchema):
    id: UUID
    product_id: UUID
    product_name: str
    receipt_item_id: UUID | None
    manufacturer_lot_code: str | None
    expiration_date: date | None
    acquired_on: date
    initial_quantity: Decimal
    unit: str
    unit_cost: Decimal | None
    currency: str | None
    tracking_policy: TrackingPolicy


class BalanceRead(LotRead):
    prepared_solution: bool
    balance_unit: str
    pending_individual: bool
    roll_film: bool
    location_id: UUID
    location_code: str
    location_name: str
    quantity: Decimal
    available_quantity: Decimal


class ExpenditureRow(CatalogueSchema):
    key: str
    label: str
    currency: str
    goods: Decimal
    shipping: Decimal | None
    discounts: Decimal | None
    other_charges: Decimal | None
    total: Decimal
