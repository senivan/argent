from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import or_

from argent.api.catalogue import Limit, Offset, Search
from argent.api.database import DatabaseSession
from argent.application.catalogue_schemas import Page
from argent.application.inventory import Inventory
from argent.application.inventory_schemas import (
    BalanceRead,
    ExpenditureRow,
    LineCancellation,
    LocationInput,
    LocationRead,
    LotRead,
    LotRegistration,
    MovementCreate,
    MovementRead,
    OrderCreate,
    OrderRead,
    OrderSummary,
    PaymentUpdate,
    ReceiptCreate,
    ReceiptRead,
    ReversalCreate,
)
from argent.application.procurement import Procurement
from argent.domain.inventory import OrderStatus
from argent.integrations.inventory import StorageLocation

procurement = APIRouter(prefix="/procurement", tags=["procurement"])
inventory = APIRouter(prefix="/inventory", tags=["inventory"])


@procurement.get("/orders")
def orders(
    session: DatabaseSession,
    q: Search = None,
    status: OrderStatus | None = None,
    supplier_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[OrderSummary]:
    items, total = Procurement(session).orders(q, status, supplier_id, limit, offset)
    return Page[OrderSummary](items=items, total=total, limit=limit, offset=offset)


@procurement.post("/orders", status_code=201)
def create_order(payload: OrderCreate, session: DatabaseSession) -> OrderRead:
    return Procurement(session).create_order(payload)


@procurement.get("/orders/{order_id}")
def order(order_id: UUID, session: DatabaseSession) -> OrderRead:
    return Procurement(session).order(order_id)


@procurement.post("/orders/{order_id}/place")
def place_order(order_id: UUID, session: DatabaseSession) -> OrderRead:
    return Procurement(session).place(order_id)


@procurement.post("/orders/{order_id}/cancel")
def cancel_order(order_id: UUID, session: DatabaseSession) -> OrderRead:
    return Procurement(session).cancel(order_id)


@procurement.put("/orders/{order_id}/payment")
def update_payment(order_id: UUID, payload: PaymentUpdate, session: DatabaseSession) -> OrderRead:
    return Procurement(session).payment(order_id, payload.payment_status)


@procurement.put("/orders/{order_id}/items/{item_id}/cancellation")
def cancel_order_item(
    order_id: UUID, item_id: UUID, payload: LineCancellation, session: DatabaseSession
) -> OrderRead:
    return Procurement(session).cancel_line(order_id, item_id, payload.cancelled_quantity)


@procurement.post("/orders/{order_id}/receipts", status_code=201)
def receive(order_id: UUID, payload: ReceiptCreate, session: DatabaseSession) -> ReceiptRead:
    return Procurement(session).receive(order_id, payload)


@procurement.get("/receipts/{receipt_id}")
def receipt(receipt_id: UUID, session: DatabaseSession) -> ReceiptRead:
    return Procurement(session).receipt(receipt_id)


@procurement.get("/expenditure")
def expenditure(
    session: DatabaseSession,
    group: Literal["supplier", "category", "month"] = "supplier",
    start: date | None = None,
    end: date | None = None,
) -> list[ExpenditureRow]:
    return Procurement(session).expenditures(group, start, end)


@inventory.get("/locations")
def locations(
    session: DatabaseSession,
    q: Search = None,
    active: bool | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[LocationRead]:
    filters = []
    if q:
        filters.append(
            or_(
                StorageLocation.code.icontains(q, autoescape=True),
                StorageLocation.name.icontains(q, autoescape=True),
            )
        )
    if active is not None:
        filters.append(StorageLocation.active == active)
    items, total = Inventory(session).catalogue.page(
        StorageLocation, StorageLocation.code, filters, limit, offset
    )
    return Page[LocationRead](items=items, total=total, limit=limit, offset=offset)


@inventory.post("/locations", status_code=201, response_model=LocationRead)
def create_location(payload: LocationInput, session: DatabaseSession) -> StorageLocation:
    return Inventory(session).save_location(payload)


@inventory.get("/locations/{location_id}", response_model=LocationRead)
def location(location_id: UUID, session: DatabaseSession) -> StorageLocation:
    return Inventory(session).catalogue.get(StorageLocation, location_id)


@inventory.put("/locations/{location_id}", response_model=LocationRead)
def update_location(
    location_id: UUID, payload: LocationInput, session: DatabaseSession
) -> StorageLocation:
    return Inventory(session).save_location(payload, location_id)


@inventory.get("/balances")
def balances(
    session: DatabaseSession,
    product_id: UUID | None = None,
    location_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[BalanceRead]:
    items, total = Inventory(session).balances(product_id, location_id, limit, offset)
    return Page[BalanceRead](items=items, total=total, limit=limit, offset=offset)


@inventory.post("/lots", status_code=201)
def register_lot(payload: LotRegistration, session: DatabaseSession) -> LotRead:
    return Inventory(session).register(payload)


@inventory.get("/lots/{lot_id}")
def lot(lot_id: UUID, session: DatabaseSession) -> LotRead:
    return Inventory(session).lot(lot_id)


@inventory.get("/movements")
def movements(
    session: DatabaseSession,
    product_id: UUID | None = None,
    lot_id: UUID | None = None,
    location_id: UUID | None = None,
    limit: Limit = 25,
    offset: Offset = 0,
) -> Page[MovementRead]:
    items, total = Inventory(session).movements(product_id, lot_id, location_id, limit, offset)
    return Page[MovementRead](items=items, total=total, limit=limit, offset=offset)


@inventory.get("/movements/{movement_id}")
def movement(movement_id: UUID, session: DatabaseSession) -> MovementRead:
    return Inventory(session).movement(movement_id)


@inventory.post("/movements", status_code=201)
def create_movement(payload: MovementCreate, session: DatabaseSession) -> MovementRead:
    return Inventory(session).move(payload)


@inventory.post("/movements/{movement_id}/reverse", status_code=201)
def reverse_movement(
    movement_id: UUID, payload: ReversalCreate, session: DatabaseSession
) -> MovementRead:
    return Inventory(session).reverse(movement_id, payload)
