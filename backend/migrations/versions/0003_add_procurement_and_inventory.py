"""Add the M2 procurement tables and inventory ledger."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "storage_locations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("location_type", sa.String(length=80), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint("parent_id <> id", name="ck_location_not_own_parent"),
        sa.ForeignKeyConstraint(["parent_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_storage_locations_parent_id"), "storage_locations", ["parent_id"], unique=False
    )
    op.create_index(
        "uq_storage_location_code_ci",
        "storage_locations",
        [sa.literal_column("lower(code)")],
        unique=True,
    )
    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference", sa.String(length=120), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), nullable=False),
        sa.Column("external_reference", sa.String(length=120), nullable=True),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("expected_delivery_date", sa.Date(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "draft",
                "ordered",
                "partially_received",
                "received",
                "cancelled",
                name="purchase_order_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "payment_status",
            sa.Enum(
                "unpaid",
                "partially_paid",
                "paid",
                "refunded",
                name="purchase_payment_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("shipping_cost", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("discount", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("other_charges", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "expected_delivery_date >= order_date", name="ck_purchase_order_expected_date"
        ),
        sa.CheckConstraint(
            "shipping_cost >= 0 AND discount >= 0 AND other_charges >= 0",
            name="ck_purchase_order_nonnegative_charges",
        ),
        sa.ForeignKeyConstraint(["supplier_id"], ["suppliers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("reference"),
    )
    op.create_index(
        op.f("ix_purchase_orders_order_date"), "purchase_orders", ["order_date"], unique=False
    )
    op.create_index(
        op.f("ix_purchase_orders_supplier_id"), "purchase_orders", ["supplier_id"], unique=False
    )
    op.create_table(
        "goods_receipts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("request_digest", sa.String(length=64), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["purchase_orders.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "order_id", name="uq_goods_receipt_order"),
        sa.UniqueConstraint("order_id", "request_id", name="uq_goods_receipt_request"),
    )
    op.create_table(
        "purchase_order_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column(
            "tracking_policy",
            sa.Enum(
                "individual",
                "quantity_based",
                "non_inventoried",
                name="purchase_item_tracking_policy",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("ordered_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("unit_discount", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column(
            "cancelled_quantity",
            sa.Numeric(precision=18, scale=6),
            server_default="0",
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "ordered_quantity > 0 AND cancelled_quantity >= 0 "
            "AND cancelled_quantity <= ordered_quantity",
            name="ck_purchase_item_quantities",
        ),
        sa.CheckConstraint(
            "unit_price >= 0 AND unit_discount >= 0 AND unit_discount <= unit_price",
            name="ck_purchase_item_prices",
        ),
        sa.ForeignKeyConstraint(["category_id"], ["product_categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["order_id"], ["purchase_orders.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "order_id", name="uq_purchase_item_order"),
        sa.UniqueConstraint("order_id", "position", name="uq_purchase_item_position"),
    )
    op.create_index(
        op.f("ix_purchase_order_items_category_id"),
        "purchase_order_items",
        ["category_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_purchase_order_items_product_id"),
        "purchase_order_items",
        ["product_id"],
        unique=False,
    )
    op.create_table(
        "goods_receipt_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("receipt_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("received_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("accepted_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("rejected_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("manufacturer_lot_code", sa.String(length=120), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column("destination_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "received_quantity > 0 AND accepted_quantity >= 0 AND rejected_quantity >= 0 "
            "AND accepted_quantity + rejected_quantity = received_quantity",
            name="ck_goods_receipt_item_quantities",
        ),
        sa.ForeignKeyConstraint(["destination_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["order_item_id", "order_id"],
            ["purchase_order_items.id", "purchase_order_items.order_id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["receipt_id", "order_id"],
            ["goods_receipts.id", "goods_receipts.order_id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("receipt_id", "position", name="uq_goods_receipt_item_position"),
    )
    op.create_index(
        op.f("ix_goods_receipt_items_order_item_id"),
        "goods_receipt_items",
        ["order_item_id"],
        unique=False,
    )
    op.create_table(
        "inventory_lots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("receipt_item_id", sa.Uuid(), nullable=True),
        sa.Column("manufacturer_lot_code", sa.String(length=120), nullable=True),
        sa.Column("expiration_date", sa.Date(), nullable=True),
        sa.Column("acquired_on", sa.Date(), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("initial_quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column(
            "tracking_policy",
            sa.Enum(
                "individual",
                "quantity_based",
                "non_inventoried",
                name="inventory_lot_tracking_policy",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.CheckConstraint(
            "tracking_policy IN ('individual', 'quantity_based')",
            name="ck_inventory_lot_tracked_stock",
        ),
        sa.CheckConstraint(
            "(unit_cost IS NULL) = (currency IS NULL) AND (unit_cost IS NULL OR unit_cost >= 0)",
            name="ck_inventory_lot_cost_basis",
        ),
        sa.CheckConstraint("initial_quantity > 0", name="ck_inventory_lot_quantity"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["receipt_item_id"], ["goods_receipt_items.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "product_id", "unit", name="uq_inventory_lot_product_unit"),
        sa.UniqueConstraint("receipt_item_id"),
    )
    op.create_index(
        op.f("ix_inventory_lots_product_id"), "inventory_lots", ["product_id"], unique=False
    )
    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("lot_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("destination_id", sa.Uuid(), nullable=True),
        sa.Column(
            "kind",
            sa.Enum(
                "receipt",
                "transfer",
                "consumption",
                "disposal",
                "adjustment",
                "reversal",
                name="inventory_movement_type",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("operation_type", sa.String(length=40), nullable=False),
        sa.Column("operation_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=True),
        sa.Column("request_digest", sa.String(length=64), nullable=True),
        sa.Column("reverses_id", sa.Uuid(), nullable=True),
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
            "(kind = 'reversal') = (reverses_id IS NOT NULL)", name="ck_inventory_movement_reversal"
        ),
        sa.CheckConstraint(
            "(request_id IS NULL) = (request_digest IS NULL)", name="ck_inventory_movement_request"
        ),
        sa.CheckConstraint(
            "(source_id IS NOT NULL OR destination_id IS NOT NULL) "
            "AND source_id IS DISTINCT FROM destination_id",
            name="ck_inventory_movement_locations",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_inventory_movement_quantity"),
        sa.ForeignKeyConstraint(["destination_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["lot_id", "product_id", "unit"],
            ["inventory_lots.id", "inventory_lots.product_id", "inventory_lots.unit"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["reverses_id"], ["inventory_movements.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_id"], ["storage_locations.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id"),
        sa.UniqueConstraint("reverses_id"),
    )
    op.create_index(
        "ix_inventory_movement_lot_destination",
        "inventory_movements",
        ["lot_id", "destination_id"],
        unique=False,
    )
    op.create_index(
        "ix_inventory_movement_lot_source",
        "inventory_movements",
        ["lot_id", "source_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_destination_id"),
        "inventory_movements",
        ["destination_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_occurred_at"),
        "inventory_movements",
        ["occurred_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_operation_id"),
        "inventory_movements",
        ["operation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_product_id"),
        "inventory_movements",
        ["product_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_source_id"), "inventory_movements", ["source_id"], unique=False
    )

    op.execute("""
        CREATE VIEW stock_balances AS
        SELECT product_id, lot_id, location_id, SUM(delta) AS quantity
        FROM (
            SELECT product_id, lot_id, destination_id AS location_id, quantity AS delta
            FROM inventory_movements WHERE destination_id IS NOT NULL
            UNION ALL
            SELECT product_id, lot_id, source_id, -quantity
            FROM inventory_movements WHERE source_id IS NOT NULL
        ) AS effects
        GROUP BY product_id, lot_id, location_id
        HAVING SUM(delta) <> 0
    """)
    op.execute("""
        CREATE FUNCTION reject_inventory_movement_changes() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Inventory movements are immutable';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER inventory_movements_immutable
        BEFORE UPDATE OR DELETE OR TRUNCATE ON inventory_movements
        FOR EACH STATEMENT EXECUTE FUNCTION reject_inventory_movement_changes()
    """)


def downgrade() -> None:
    op.execute("DROP VIEW stock_balances")
    op.execute("DROP TRIGGER inventory_movements_immutable ON inventory_movements")
    op.execute("DROP FUNCTION reject_inventory_movement_changes()")
    op.drop_index(op.f("ix_inventory_movements_source_id"), table_name="inventory_movements")
    op.drop_index(op.f("ix_inventory_movements_product_id"), table_name="inventory_movements")
    op.drop_index(op.f("ix_inventory_movements_operation_id"), table_name="inventory_movements")
    op.drop_index(op.f("ix_inventory_movements_occurred_at"), table_name="inventory_movements")
    op.drop_index(op.f("ix_inventory_movements_destination_id"), table_name="inventory_movements")
    op.drop_index("ix_inventory_movement_lot_source", table_name="inventory_movements")
    op.drop_index("ix_inventory_movement_lot_destination", table_name="inventory_movements")
    op.drop_table("inventory_movements")
    op.drop_index(op.f("ix_inventory_lots_product_id"), table_name="inventory_lots")
    op.drop_table("inventory_lots")
    op.drop_index(op.f("ix_goods_receipt_items_order_item_id"), table_name="goods_receipt_items")
    op.drop_table("goods_receipt_items")
    op.drop_index(op.f("ix_purchase_order_items_product_id"), table_name="purchase_order_items")
    op.drop_index(op.f("ix_purchase_order_items_category_id"), table_name="purchase_order_items")
    op.drop_table("purchase_order_items")
    op.drop_table("goods_receipts")
    op.drop_index(op.f("ix_purchase_orders_supplier_id"), table_name="purchase_orders")
    op.drop_index(op.f("ix_purchase_orders_order_date"), table_name="purchase_orders")
    op.drop_table("purchase_orders")
    op.drop_index("uq_storage_location_code_ci", table_name="storage_locations")
    op.drop_index(op.f("ix_storage_locations_parent_id"), table_name="storage_locations")
    op.drop_table("storage_locations")
