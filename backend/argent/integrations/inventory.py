from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from argent.domain.catalogue import TrackingPolicy
from argent.domain.inventory import MovementType, OrderStatus, PaymentStatus
from argent.integrations.catalogue import enum_column
from argent.integrations.postgres import Base

QUANTITY = sa.Numeric(18, 6)
MONEY = sa.Numeric(18, 4)


class StorageLocation(Base):
    __tablename__ = "storage_locations"
    __table_args__ = (
        sa.CheckConstraint("parent_id <> id", name="ck_location_not_own_parent"),
        sa.Index("uq_storage_location_code_ci", sa.text("lower(code)"), unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(sa.String(80))
    name: Mapped[str] = mapped_column(sa.String(200))
    parent_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("storage_locations.id", ondelete="RESTRICT"), index=True
    )
    location_type: Mapped[str] = mapped_column(sa.String(80))
    notes: Mapped[str | None] = mapped_column(sa.Text)
    active: Mapped[bool] = mapped_column(server_default=sa.true())


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        sa.CheckConstraint(
            "shipping_cost >= 0 AND discount >= 0 AND other_charges >= 0",
            name="ck_purchase_order_nonnegative_charges",
        ),
        sa.CheckConstraint(
            "expected_delivery_date >= order_date", name="ck_purchase_order_expected_date"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    reference: Mapped[str] = mapped_column(sa.String(120), unique=True)
    supplier_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("suppliers.id", ondelete="RESTRICT"), index=True
    )
    external_reference: Mapped[str | None] = mapped_column(sa.String(120))
    order_date: Mapped[date] = mapped_column(index=True)
    expected_delivery_date: Mapped[date | None]
    status: Mapped[OrderStatus] = mapped_column(enum_column(OrderStatus, "purchase_order_status"))
    payment_status: Mapped[PaymentStatus] = mapped_column(
        enum_column(PaymentStatus, "purchase_payment_status")
    )
    currency: Mapped[str] = mapped_column(sa.String(3))
    shipping_cost: Mapped[Decimal] = mapped_column(MONEY)
    discount: Mapped[Decimal] = mapped_column(MONEY)
    other_charges: Mapped[Decimal] = mapped_column(MONEY)
    notes: Mapped[str | None] = mapped_column(sa.Text)

    items: Mapped[list[PurchaseOrderItem]] = relationship(
        lazy="selectin", order_by=lambda: PurchaseOrderItem.position
    )


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        sa.UniqueConstraint("id", "order_id", name="uq_purchase_item_order"),
        sa.UniqueConstraint("order_id", "position", name="uq_purchase_item_position"),
        sa.CheckConstraint(
            "ordered_quantity > 0 AND cancelled_quantity >= 0 "
            "AND cancelled_quantity <= ordered_quantity",
            name="ck_purchase_item_quantities",
        ),
        sa.CheckConstraint(
            "unit_price >= 0 AND unit_discount >= 0 AND unit_discount <= unit_price",
            name="ck_purchase_item_prices",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(sa.ForeignKey("purchase_orders.id", ondelete="RESTRICT"))
    position: Mapped[int]
    product_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    category_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("product_categories.id", ondelete="RESTRICT"), index=True
    )
    unit: Mapped[str] = mapped_column(sa.String(32))
    tracking_policy: Mapped[TrackingPolicy] = mapped_column(
        enum_column(TrackingPolicy, "purchase_item_tracking_policy")
    )
    ordered_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit_price: Mapped[Decimal] = mapped_column(MONEY)
    unit_discount: Mapped[Decimal] = mapped_column(MONEY)
    cancelled_quantity: Mapped[Decimal] = mapped_column(QUANTITY, server_default="0")
    notes: Mapped[str | None] = mapped_column(sa.Text)


class GoodsReceipt(Base):
    __tablename__ = "goods_receipts"
    __table_args__ = (
        sa.UniqueConstraint("id", "order_id", name="uq_goods_receipt_order"),
        sa.UniqueConstraint("order_id", "request_id", name="uq_goods_receipt_request"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(sa.ForeignKey("purchase_orders.id", ondelete="RESTRICT"))
    request_id: Mapped[UUID]
    request_digest: Mapped[str] = mapped_column(sa.String(64))
    received_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(sa.Text)
    actor: Mapped[str] = mapped_column(sa.String(120))

    items: Mapped[list[GoodsReceiptItem]] = relationship(
        lazy="selectin",
        order_by=lambda: GoodsReceiptItem.position,
        foreign_keys=lambda: [GoodsReceiptItem.receipt_id, GoodsReceiptItem.order_id],
    )


class GoodsReceiptItem(Base):
    __tablename__ = "goods_receipt_items"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ("receipt_id", "order_id"),
            ("goods_receipts.id", "goods_receipts.order_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ("order_item_id", "order_id"),
            ("purchase_order_items.id", "purchase_order_items.order_id"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("receipt_id", "position", name="uq_goods_receipt_item_position"),
        sa.CheckConstraint(
            "received_quantity > 0 AND accepted_quantity >= 0 AND rejected_quantity >= 0 "
            "AND accepted_quantity + rejected_quantity = received_quantity",
            name="ck_goods_receipt_item_quantities",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    receipt_id: Mapped[UUID]
    order_id: Mapped[UUID]
    order_item_id: Mapped[UUID] = mapped_column(index=True)
    position: Mapped[int]
    received_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    accepted_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    rejected_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    manufacturer_lot_code: Mapped[str | None] = mapped_column(sa.String(120))
    expiration_date: Mapped[date | None]
    destination_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("storage_locations.id", ondelete="RESTRICT")
    )


class InventoryLot(Base):
    __tablename__ = "inventory_lots"
    __table_args__ = (
        sa.UniqueConstraint("id", "product_id", "unit", name="uq_inventory_lot_product_unit"),
        sa.CheckConstraint("initial_quantity > 0", name="ck_inventory_lot_quantity"),
        sa.CheckConstraint(
            "(unit_cost IS NULL) = (currency IS NULL) AND (unit_cost IS NULL OR unit_cost >= 0)",
            name="ck_inventory_lot_cost_basis",
        ),
        sa.CheckConstraint(
            "tracking_policy IN ('individual', 'quantity_based')",
            name="ck_inventory_lot_tracked_stock",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    product_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("products.id", ondelete="RESTRICT"), index=True
    )
    receipt_item_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("goods_receipt_items.id", ondelete="RESTRICT"), unique=True
    )
    manufacturer_lot_code: Mapped[str | None] = mapped_column(sa.String(120))
    expiration_date: Mapped[date | None]
    acquired_on: Mapped[date]
    unit_cost: Mapped[Decimal | None] = mapped_column(MONEY)
    currency: Mapped[str | None] = mapped_column(sa.String(3))
    initial_quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit: Mapped[str] = mapped_column(sa.String(32))
    tracking_policy: Mapped[TrackingPolicy] = mapped_column(
        enum_column(TrackingPolicy, "inventory_lot_tracking_policy")
    )


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        sa.ForeignKeyConstraint(
            ("lot_id", "product_id", "unit"),
            ("inventory_lots.id", "inventory_lots.product_id", "inventory_lots.unit"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_inventory_movement_quantity"),
        sa.CheckConstraint(
            "(source_id IS NOT NULL OR destination_id IS NOT NULL) "
            "AND source_id IS DISTINCT FROM destination_id",
            name="ck_inventory_movement_locations",
        ),
        sa.CheckConstraint(
            "(kind = 'receipt' AND source_id IS NULL AND destination_id IS NOT NULL) OR "
            "(kind = 'transfer' AND source_id IS NOT NULL AND destination_id IS NOT NULL) OR "
            "(kind IN ('consumption', 'disposal') AND source_id IS NOT NULL "
            "AND destination_id IS NULL) OR "
            "(kind = 'adjustment' AND ((source_id IS NULL) <> (destination_id IS NULL))) OR "
            "kind = 'reversal'",
            name="ck_inventory_movement_direction",
        ),
        sa.CheckConstraint(
            "(kind = 'reversal') = (reverses_id IS NOT NULL)",
            name="ck_inventory_movement_reversal",
        ),
        sa.CheckConstraint(
            "(request_id IS NULL) = (request_digest IS NULL)",
            name="ck_inventory_movement_request",
        ),
        sa.Index("ix_inventory_movement_lot_source", "lot_id", "source_id"),
        sa.Index("ix_inventory_movement_lot_destination", "lot_id", "destination_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    product_id: Mapped[UUID] = mapped_column(index=True)
    lot_id: Mapped[UUID]
    quantity: Mapped[Decimal] = mapped_column(QUANTITY)
    unit: Mapped[str] = mapped_column(sa.String(32))
    source_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("storage_locations.id", ondelete="RESTRICT"), index=True
    )
    destination_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("storage_locations.id", ondelete="RESTRICT"), index=True
    )
    kind: Mapped[MovementType] = mapped_column(enum_column(MovementType, "inventory_movement_type"))
    occurred_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), index=True)
    operation_type: Mapped[str] = mapped_column(sa.String(40))
    operation_id: Mapped[UUID] = mapped_column(index=True)
    reason: Mapped[str] = mapped_column(sa.String(200))
    notes: Mapped[str | None] = mapped_column(sa.Text)
    actor: Mapped[str] = mapped_column(sa.String(120))
    request_id: Mapped[UUID | None] = mapped_column(unique=True)
    request_digest: Mapped[str | None] = mapped_column(sa.String(64))
    reverses_id: Mapped[UUID | None] = mapped_column(
        sa.ForeignKey("inventory_movements.id", ondelete="RESTRICT"), unique=True
    )


stock_balances = sa.table(
    "stock_balances",
    sa.column("product_id", sa.Uuid()),
    sa.column("lot_id", sa.Uuid()),
    sa.column("location_id", sa.Uuid()),
    sa.column("quantity", sa.Numeric()),
)
