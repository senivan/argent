# M3 physical rolls and laboratory records

**Status** Accepted

## Inventory authority

A purchase line, receipt item, acquisition lot and M2 movement record the agreed and accepted quantity in the SKU's purchasing unit. An individually tracked roll-film SKU is a retail package. A receipt accepting two three-packs makes one lot, one movement for two packages, and six durable roll records. All writes use the existing receipt transaction and request ID. A rejected unit creates no roll. Sheet film continues to use the existing inventory model.

For a materialized film lot, the user-facing stock projection replaces that lot's package balance with counts of unexposed physical rolls in active storage locations. The original M2 ledger and per-package cost remain available for audit. A roll loaded into a camera, exposed, developed, lost or discarded is excluded from availability. Direct registrations with unknown acquisition provenance appear in the Film inventory and its available-roll summary. They do not create fictional purchase orders, lot cost, or receipts.

Old M2 film lots retain the pending package balance until an operator confirms the historical rolls-per-package count. Reconciliation uses the current ledger balance, preserves the lot and original receipt, and creates the initial placement and event at reconciliation time. Once a roll lot or equipment lot has instances, the original quantity movement cannot be reversed through M2. Use film correction events for disposition. An equipment record may reference an individually tracked non-film lot. Registration consumes one pending unit and defaults its acquisition date from the lot.

The catalogue locks the tracking policy, purchasing unit, emulsion, format and package contents once referenced. Verified multipack imports use the package unit. Any existing ambiguous catalogue unit needs operator review before accepting another delivery.

## Roll state and storage

The service validates transitions while holding a PostgreSQL row lock on the roll. Unique partial indexes protect one open assignment per roll and camera and one open storage interval per roll. Camera and destination container locks serialize concurrent capacity and assignment decisions. A container move takes roll locks before its container lock, checks for changed occupancy, and records new location intervals and lifecycle events in one transaction.

A roll can load while unexposed or partially exposed. Unloading can leave it unexposed, partially exposed or exposed as permitted by its history. A new assignment preserves earlier shooting sessions. Exposed rolls can change priority and enter awaiting development. Development records coexist with the previous exposure and storage intervals. Loss, disposal and explicit corrections preserve past events. The database rejects changes to lifecycle-event rows.

Direct and container storage share an interval table. Each interval has a stable location reference and optional container reference. A numbered tray position has capacity one. Reusable pods and canisters have configured format and capacity rules. Verified protection claims require recorded evidence. Moving a container records the new location for all rolls inside it.

## External development and archival

The queue sorts by manual priority and then by oldest known exposure end. Unknown exposure times remain visible. UTC timestamps are used for known shooting times. Dates without times remain dates. Registering already exposed stock can include known shooting details without inventing a camera assignment. External development records may omit the laboratory, date, process, developer, duration and temperature when unknown.

A developed roll may occupy several configured binder sleeves. A sleeve holds one roll. Strip and frame ranges are optional. Physical archival is independent of digital records. M3 adds neither digital storage nor a digitisation workflow. It also adds no chemistry recipes, telemetry or preservation deadlines.

## Deployment

Apply Alembic revision `0004` using the existing Compose migration service before running M3. The upgrade adds tables and indexes and does not synthesize roll history for existing stock. Backup and restore is the safe rollback path once M3 records exist. Downgrading to `0003` drops M3 history.

M3 handles roll formats and single-roll cameras. Multi-roll cameras, sheet-film instances, physical re-filing of archives, and correction of archived sleeve ranges are outside the current workflow. The browser records one sleeve per submission and the API accepts multiple sleeves atomically. Browser camera access follows existing secure-context requirements. The local deployment still uses operator labels and requires authenticated access controls before exposure beyond the trusted development environment.
