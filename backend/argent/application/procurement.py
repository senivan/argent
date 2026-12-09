from datetime import UTC, date, datetime
from decimal import Decimal, localcontext
from typing import Literal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Session

from argent.application.catalogue import (
    Catalogue,
    CatalogueConflict,
    CatalogueInvalid,
    CatalogueNotFound,
)
from argent.application.chemical_stock import check_package_unit
from argent.application.film_instances import add_lot_rolls
from argent.application.inventory import Inventory, check_unit, lock_products, request_digest
from argent.application.inventory_schemas import (
    ExpenditureRow,
    OrderCreate,
    OrderLineRead,
    OrderRead,
    OrderSummary,
    ReceiptCreate,
    ReceiptLineRead,
    ReceiptRead,
)
from argent.domain.catalogue import TrackingPolicy
from argent.domain.inventory import MovementType, OrderStatus, PaymentStatus
from argent.integrations.catalogue import Product, ProductCategory, Supplier
from argent.integrations.chemistry import ChemicalProduct
from argent.integrations.film import FilmRoll
from argent.integrations.inventory import (
    GoodsReceipt,
    GoodsReceiptItem,
    InventoryLot,
    InventoryMovement,
    PurchaseOrder,
    PurchaseOrderItem,
)

OPEN_ORDERS = (OrderStatus.ORDERED, OrderStatus.PARTIALLY_RECEIVED)


class Procurement:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.catalogue = Catalogue(session)
        self.inventory = Inventory(session)

    def create_order(self, payload: OrderCreate) -> OrderRead:
        supplier = self.session.get(Supplier, payload.supplier_id)
        if supplier is None or not supplier.active:
            raise CatalogueInvalid("Choose an active supplier.")
        products = lock_products(self.session, {item.product_id for item in payload.items})
        order = PurchaseOrder(
            **payload.model_dump(exclude={"items", "reference"}),
            reference=payload.reference
            or f"PO-{payload.order_date:%Y%m%d}-{uuid4().hex[:8].upper()}",
            status=OrderStatus.DRAFT,
            payment_status=PaymentStatus.UNPAID,
        )
        for position, item in enumerate(payload.items, start=1):
            product = products[item.product_id]
            if not product.active:
                raise CatalogueInvalid("Choose active products for the order.")
            check_unit(item.ordered_quantity, product.unit, product.unit, product.tracking_policy)
            order.items.append(
                PurchaseOrderItem(
                    **item.model_dump(),
                    position=position,
                    category_id=product.category_id,
                    unit=product.unit,
                    tracking_policy=product.tracking_policy,
                    cancelled_quantity=Decimal(0),
                )
            )
        if _order_totals(order)[1] < 0:
            raise CatalogueInvalid("The order discount exceeds the goods and charges.")
        self.session.add(order)
        self.session.commit()
        return self.order(order.id)

    def place(self, order_id: UUID) -> OrderRead:
        order = self._lock_order(order_id)
        if order.status == OrderStatus.ORDERED:
            return self.order(order_id)
        if order.status != OrderStatus.DRAFT:
            raise CatalogueConflict("Only draft orders can be placed.")
        order.status = OrderStatus.ORDERED
        self.session.commit()
        return self.order(order_id)

    def payment(self, order_id: UUID, status: PaymentStatus) -> OrderRead:
        order = self._lock_order(order_id)
        order.payment_status = status
        self.session.commit()
        return self.order(order_id)

    def cancel(self, order_id: UUID) -> OrderRead:
        order = self._lock_order(order_id)
        if order.status == OrderStatus.CANCELLED:
            return self.order(order_id)
        if order.status not in (*OPEN_ORDERS, OrderStatus.DRAFT):
            raise CatalogueConflict("This order has no outstanding items to cancel.")
        totals = self._received_quantities(order_id)
        for item in order.items:
            item.cancelled_quantity = item.ordered_quantity - totals.get(item.id, (0, 0, 0))[1]
        self._update_status(order, totals)
        self.session.commit()
        return self.order(order_id)

    def cancel_line(self, order_id: UUID, line_id: UUID, quantity: Decimal) -> OrderRead:
        order = self._lock_order(order_id)
        item = next((item for item in order.items if item.id == line_id), None)
        if item is None:
            raise CatalogueNotFound("Purchase order item not found.")
        if quantity == item.cancelled_quantity:
            return self.order(order_id)
        if order.status not in OPEN_ORDERS:
            raise CatalogueConflict("Line cancellations require an outstanding order.")
        check_unit(quantity, item.unit, item.unit, item.tracking_policy)
        totals = self._received_quantities(order_id)
        accepted = totals.get(line_id, (0, 0, 0))[1]
        if quantity < item.cancelled_quantity or quantity + accepted > item.ordered_quantity:
            raise CatalogueConflict(
                "The cancellation exceeds the outstanding quantity or undoes a cancellation."
            )
        item.cancelled_quantity = quantity
        self._update_status(order, totals)
        self.session.commit()
        return self.order(order_id)

    def receive(self, order_id: UUID, payload: ReceiptCreate) -> ReceiptRead:
        order = self._lock_order(order_id)
        digest = request_digest("receipt", payload, order_id)
        existing = self.session.scalar(
            sa.select(GoodsReceipt).where(
                GoodsReceipt.order_id == order_id, GoodsReceipt.request_id == payload.request_id
            )
        )
        if existing is not None:
            if existing.request_digest != digest:
                raise CatalogueConflict(
                    "This receipt request ID was already used with different inputs."
                )
            return self._receipt_read(existing)
        if order.status not in OPEN_ORDERS:
            raise CatalogueConflict("Only outstanding orders can receive deliveries.")

        totals = self._received_quantities(order_id)
        order_items = {item.id: item for item in order.items}
        remaining = {
            item.id: item.ordered_quantity
            - item.cancelled_quantity
            - totals.get(item.id, (0, 0, 0))[1]
            for item in order.items
        }
        lock_products(
            self.session,
            {
                order_items[item.order_item_id].product_id
                for item in payload.items
                if item.order_item_id in order_items
            },
        )
        locations = self.inventory.lock_locations(
            {item.destination_id for item in payload.items if item.destination_id is not None}
        )
        received_at = payload.received_at or datetime.now(UTC)
        receipt = GoodsReceipt(
            order_id=order.id,
            request_id=payload.request_id,
            request_digest=digest,
            received_at=received_at,
            notes=payload.notes,
            actor=payload.actor,
        )
        self.session.add(receipt)
        self.session.flush()
        for position, entry in enumerate(payload.items, start=1):
            item = order_items.get(entry.order_item_id)
            if item is None:
                raise CatalogueInvalid("A receipt item does not belong to this purchase order.")
            check_unit(entry.received_quantity, entry.unit, item.unit, item.tracking_policy)
            check_unit(entry.accepted_quantity, entry.unit, item.unit, item.tracking_policy)
            check_package_unit(self.session, item.product_id, item.unit, entry.received_quantity)
            check_package_unit(self.session, item.product_id, item.unit, entry.accepted_quantity)
            if entry.received_quantity > remaining[item.id]:
                raise CatalogueConflict("Receipt quantity exceeds the outstanding order quantity.")
            remaining[item.id] -= entry.received_quantity

            receipt_item = GoodsReceiptItem(
                **entry.model_dump(exclude={"unit"}),
                order_id=order.id,
                receipt_id=receipt.id,
                position=position,
            )
            self.session.add(receipt_item)
            if entry.accepted_quantity and item.tracking_policy != TrackingPolicy.NON_INVENTORIED:
                if entry.destination_id is None:
                    raise CatalogueInvalid("Accepted tracked stock requires a destination.")
                self.inventory.check_destination(locations[entry.destination_id])
                self.session.flush()
                self._receive_stock(order, item, receipt, receipt_item)

        self._update_status(order, self._received_quantities(order_id))
        self.session.commit()
        return self._receipt_read(receipt)

    def _receive_stock(
        self,
        order: PurchaseOrder,
        item: PurchaseOrderItem,
        receipt: GoodsReceipt,
        entry: GoodsReceiptItem,
    ) -> None:
        lot = InventoryLot(
            product_id=item.product_id,
            receipt_item_id=entry.id,
            manufacturer_lot_code=entry.manufacturer_lot_code,
            expiration_date=entry.expiration_date,
            acquired_on=receipt.received_at.astimezone(UTC).date(),
            unit_cost=item.unit_price - item.unit_discount,
            currency=order.currency,
            initial_quantity=entry.accepted_quantity,
            unit=item.unit,
            tracking_policy=item.tracking_policy,
        )
        self.session.add(lot)
        self.session.flush()
        self.session.add(
            InventoryMovement(
                product_id=item.product_id,
                lot_id=lot.id,
                quantity=entry.accepted_quantity,
                unit=item.unit,
                destination_id=entry.destination_id,
                kind=MovementType.RECEIPT,
                occurred_at=receipt.received_at,
                operation_type="goods_receipt",
                operation_id=receipt.id,
                reason="Accept purchase delivery",
                notes=receipt.notes,
                actor=receipt.actor,
            )
        )
        add_lot_rolls(
            self.session,
            lot,
            entry.destination_id,
            receipt.received_at,
            receipt.actor,
            "goods_receipt",
            receipt.id,
        )

    def orders(
        self,
        q: str | None,
        status: OrderStatus | None,
        supplier_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[list[OrderSummary], int]:
        query = sa.select(PurchaseOrder, Supplier.name).join(Supplier)
        if status is not None:
            query = query.where(PurchaseOrder.status == status)
        if supplier_id is not None:
            query = query.where(PurchaseOrder.supplier_id == supplier_id)
        if q:
            query = query.where(
                sa.or_(
                    PurchaseOrder.reference.icontains(q, autoescape=True),
                    PurchaseOrder.external_reference.icontains(q, autoescape=True),
                    Supplier.name.icontains(q, autoescape=True),
                )
            )
        total = self.session.scalar(sa.select(sa.func.count()).select_from(query.subquery()))
        rows = self.session.execute(
            query.order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.reference)
            .limit(limit)
            .offset(offset)
        ).all()
        return [OrderSummary(**_summary(order, name)) for order, name in rows], total or 0

    def order(self, order_id: UUID) -> OrderRead:
        order = self.catalogue.get(PurchaseOrder, order_id)
        supplier = self.catalogue.get(Supplier, order.supplier_id)
        totals = self._received_quantities(order_id)
        names = dict(
            self.session.execute(
                sa.select(Product.id, Product.name).where(
                    Product.id.in_({item.product_id for item in order.items})
                )
            ).all()
        )
        items = []
        for item in order.items:
            received, accepted, rejected = totals.get(item.id, (0, 0, 0))
            items.append(
                OrderLineRead(
                    **{field: getattr(item, field) for field in _ORDER_LINE_FIELDS},
                    product_name=names[item.product_id],
                    received_quantity=received,
                    accepted_quantity=accepted,
                    rejected_quantity=rejected,
                    outstanding_quantity=item.ordered_quantity - item.cancelled_quantity - accepted,
                )
            )
        receipts = self.session.scalars(
            sa.select(GoodsReceipt)
            .where(GoodsReceipt.order_id == order_id)
            .order_by(GoodsReceipt.received_at, GoodsReceipt.id)
        ).all()
        goods, total = _order_totals(order)
        return OrderRead(
            **_summary(order, supplier.name),
            items=items,
            receipts=[self._receipt_read(receipt) for receipt in receipts],
            goods_total=goods,
            order_total=total,
        )

    def receipt(self, receipt_id: UUID) -> ReceiptRead:
        return self._receipt_read(self.catalogue.get(GoodsReceipt, receipt_id))

    def _receipt_read(self, receipt: GoodsReceipt) -> ReceiptRead:
        lots = dict(
            self.session.execute(
                sa.select(InventoryLot.receipt_item_id, InventoryLot.id).where(
                    InventoryLot.receipt_item_id.in_({item.id for item in receipt.items})
                )
            ).all()
        )
        roll_counts = dict(
            self.session.execute(
                sa.select(FilmRoll.lot_id, sa.func.count())
                .where(FilmRoll.lot_id.in_(lots.values()))
                .group_by(FilmRoll.lot_id)
            ).all()
        )
        chemical_lots = set(
            self.session.scalars(
                sa.select(InventoryLot.id)
                .join(ChemicalProduct, ChemicalProduct.product_id == InventoryLot.product_id)
                .where(InventoryLot.id.in_(lots.values()))
            )
        )
        return ReceiptRead(
            id=receipt.id,
            order_id=receipt.order_id,
            request_id=receipt.request_id,
            actor=receipt.actor,
            received_at=receipt.received_at,
            notes=receipt.notes,
            items=[
                ReceiptLineRead(
                    lot_id=lots.get(item.id),
                    film_roll_count=roll_counts.get(lots.get(item.id), 0),
                    chemical_stock=lots.get(item.id) in chemical_lots,
                    **{
                        field: getattr(item, field)
                        for field in ReceiptLineRead.model_fields
                        if field not in ("lot_id", "film_roll_count", "chemical_stock")
                    },
                )
                for item in receipt.items
            ],
        )

    def _lock_order(self, order_id: UUID) -> PurchaseOrder:
        order = self.session.scalar(
            sa.select(PurchaseOrder).where(PurchaseOrder.id == order_id).with_for_update()
        )
        if order is None:
            raise CatalogueNotFound("Purchase order not found.")
        return order

    def _received_quantities(self, order_id: UUID) -> dict[UUID, tuple[Decimal, Decimal, Decimal]]:
        rows = self.session.execute(
            sa.select(
                GoodsReceiptItem.order_item_id,
                sa.func.sum(GoodsReceiptItem.received_quantity),
                sa.func.sum(GoodsReceiptItem.accepted_quantity),
                sa.func.sum(GoodsReceiptItem.rejected_quantity),
            )
            .where(GoodsReceiptItem.order_id == order_id)
            .group_by(GoodsReceiptItem.order_item_id)
        )
        return {
            item_id: (received, accepted, rejected)
            for item_id, received, accepted, rejected in rows
        }

    @staticmethod
    def _update_status(
        order: PurchaseOrder, totals: dict[UUID, tuple[Decimal, Decimal, Decimal]]
    ) -> None:
        accepted = any(totals.get(item.id, (0, 0, 0))[1] for item in order.items)
        outstanding = any(
            item.ordered_quantity > item.cancelled_quantity + totals.get(item.id, (0, 0, 0))[1]
            for item in order.items
        )
        if outstanding:
            order.status = OrderStatus.PARTIALLY_RECEIVED if accepted else OrderStatus.ORDERED
        else:
            order.status = OrderStatus.RECEIVED if accepted else OrderStatus.CANCELLED

    def expenditures(
        self,
        group: Literal["supplier", "category", "month"],
        start: date | None,
        end: date | None,
    ) -> list[ExpenditureRow]:
        if start is not None and end is not None and start > end:
            raise CatalogueInvalid("The start date cannot be after the end date.")
        wheres = [PurchaseOrder.status.not_in((OrderStatus.DRAFT, OrderStatus.CANCELLED))]
        if start is not None:
            wheres.append(PurchaseOrder.order_date >= start)
        if end is not None:
            wheres.append(PurchaseOrder.order_date <= end)
        line_total = (PurchaseOrderItem.ordered_quantity - PurchaseOrderItem.cancelled_quantity) * (
            PurchaseOrderItem.unit_price - PurchaseOrderItem.unit_discount
        )
        if group == "category":
            rows = self.session.execute(
                sa.select(
                    ProductCategory.id,
                    ProductCategory.name,
                    PurchaseOrder.currency,
                    sa.func.sum(line_total),
                )
                .select_from(PurchaseOrderItem)
                .join(PurchaseOrder)
                .join(ProductCategory)
                .where(*wheres)
                .group_by(ProductCategory.id, ProductCategory.name, PurchaseOrder.currency)
                .order_by(ProductCategory.name, PurchaseOrder.currency)
            )
            return [
                ExpenditureRow(
                    key=str(identifier),
                    label=label,
                    currency=currency,
                    goods=goods,
                    total=goods,
                    shipping=None,
                    discounts=None,
                    other_charges=None,
                )
                for identifier, label, currency, goods in rows
            ]

        line_totals = (
            sa.select(PurchaseOrderItem.order_id, sa.func.sum(line_total).label("goods"))
            .group_by(PurchaseOrderItem.order_id)
            .subquery()
        )
        month = sa.cast(sa.func.date_trunc("month", PurchaseOrder.order_date), sa.Date)
        key, label = (Supplier.id, Supplier.name) if group == "supplier" else (month, month)
        query = (
            sa.select(
                key,
                label,
                PurchaseOrder.currency,
                sa.func.sum(line_totals.c.goods),
                sa.func.sum(PurchaseOrder.shipping_cost),
                sa.func.sum(PurchaseOrder.discount),
                sa.func.sum(PurchaseOrder.other_charges),
            )
            .select_from(PurchaseOrder)
            .join(line_totals, line_totals.c.order_id == PurchaseOrder.id)
        )
        if group == "supplier":
            query = query.join(Supplier)
        rows = self.session.execute(
            query.where(*wheres)
            .group_by(key, label, PurchaseOrder.currency)
            .order_by(label, PurchaseOrder.currency)
        )
        with localcontext() as context:
            context.prec = 64
            return [
                ExpenditureRow(
                    key=str(identifier),
                    label=str(name)[:7] if group == "month" else name,
                    currency=currency,
                    goods=goods,
                    shipping=shipping,
                    discounts=discount,
                    other_charges=charges,
                    total=goods + shipping + charges - discount,
                )
                for identifier, name, currency, goods, shipping, discount, charges in rows
            ]


_ORDER_LINE_FIELDS = (
    "id",
    "product_id",
    "category_id",
    "unit",
    "tracking_policy",
    "ordered_quantity",
    "unit_price",
    "unit_discount",
    "cancelled_quantity",
    "notes",
)


def _summary(order: PurchaseOrder, name: str) -> dict:
    return {
        "supplier_name": name,
        **{
            field: getattr(order, field)
            for field in OrderSummary.model_fields
            if field != "supplier_name"
        },
    }


def _order_totals(order: PurchaseOrder) -> tuple[Decimal, Decimal]:
    with localcontext() as context:
        context.prec = 64
        goods = sum(
            (
                (item.ordered_quantity - item.cancelled_quantity)
                * (item.unit_price - item.unit_discount)
                for item in order.items
            ),
            Decimal(0),
        )
        return goods, goods + order.shipping_cost + order.other_charges - order.discount
