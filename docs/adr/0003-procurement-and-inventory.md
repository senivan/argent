# M2 procurement and inventory

**Status** Accepted

PostgreSQL stores supplier orders, agreed line terms, deliveries, lots, storage locations and movements. The existing catalogue supplies referenced SKUs. Order lines snapshot the category, unit, tracking policy and agreed price. Product units and tracking policies become fixed once an order line or lot references the product. Catalogue prices can change independently.

## Orders and receiving

Orders start as drafts. Placing them allows one or more receipts. Payment status is an independent operator-maintained label. An order can be partially received and then completed by additional acceptances, cancellation of the outstanding amount, or both. An order with no accepted units and no remaining commitments is cancelled. Received means the physical delivery count, including rejected items. Accepted units reduce the outstanding amount and create stock when the SKU is tracked. Rejected units may be replaced by a subsequent delivery. A receipt may deliver at most the outstanding quantity across all its lines at the time it is recorded.

The receipt API accepts multiple entries for an order item when a shipment is split by lot or location. Each accepted tracked entry creates its own lot and receipt movement. Receipt insertion, lot creation, movement insertion and fulfilment updates commit as one transaction. Receipt entries retain the original delivery quantities and provenance. Reversing their movements corrects stock while leaving the delivery history and fulfilment figures intact.

Receipt creation requires a client-generated UUID per order. Standalone stock operations require a client-generated UUID unique across those operations. Reusing the UUID with the same payload returns the existing result. Reusing it with different inputs fails. A new UUID represents a new operation. Delivery references do not provide cross-request deduplication.

## Inventory ledger

Revision `0003` creates the tables, an immutable movement trigger, and the `stock_balances` view. The view adds destination quantities and subtracts source quantities, grouping by product, lot and location. There is no mutable stock counter. Application services acquire PostgreSQL row locks on affected products in UUID order before reading source balances or inserting movements. Orders are locked before their receipts or cancellations are evaluated. Storage locations are locked for validations during operations, and a separate transaction-level advisory lock serializes edits to the location hierarchy.

Transfers conserve lot identity and unit cost. Consumers, disposals, negative adjustments and reversals must have sufficient source stock. Adjustments and reversals require a reason. A reversal swaps the original endpoints, keeps the quantity and unit, and points to the original movement. Each movement can be reversed once. Storage destinations must be active. An inactive location can still be queried and emptied.

Quantity-based SKUs have fungible stock within each lot and location. Individually tracked SKUs are received and registered in whole units with lot provenance. Their balances are shown as pending registration, with zero available quantity. Ordinary stock operations reject those lots. M3 can create instances from this pending quantity. A receipt or registration can still be reversed if the stock remains in place. Non-inventoried items can be received without stock entries.

Previously owned stock enters through a lot registration and an adjustment movement. Its cost and currency are optional as a pair. Operator names are user-entered labels in the private deployment, with `local-operator` as the default. Argent currently has no authenticated identities.

## Costs and reporting

Quantities allow six decimal places and monetary inputs allow four. Decimal arithmetic and PostgreSQL numeric preserve extended line totals. Unit discounts are per unit. Received lots record the agreed unit price less that discount, in the order currency. Shipping, order-level discounts and other charges stay at order level. Argent reports them by supplier or month and displays goods-only totals by the category captured on the order line. It does not allocate those charges to lots or categories.

Expenditure reports placed, non-cancelled order commitments by order date after line cancellations. They keep currencies separate and include unpaid commitments. Payment amounts, invoices, refunds and exchange rates are outside this milestone.

The API exposes these workflows under `/procurement` and `/inventory`. The UI can record one destination per order line on each receipt. Split delivery entries for the same line are available through the receipt API. Order commercial terms are entered when the draft is created. To replace them, cancel the draft and create another. Barcode scans select an existing product for receiving or filter stock. Saving a receipt or movement requires a separate form submission.

Deploy with the existing Compose migration job. M2 migrates existing M1 data in place and seeds no business records. Downgrading from `0003` removes procurement, storage and stock data. Back up the database before any downgrade.
