# M4.1 chemical catalogue and inventory

**Status** Accepted

## Catalogue and provenance

Chemical substances are independent of purchasable SKUs. A quantity-tracked product can have a chemical specification with physical form, processing role, documented supply size, and separate SDS and technical document URLs. Optional composition entries reference a substance and require a published source. Unknown composition stays unknown. Argent stores document references and operator observations without retrieving documents or deriving classifications, compatibility, or disposal guidance.

A multicomponent kit is a `package` SKU with named contents declared in the exact units of separately specified component SKUs. A single packaged concentrate can keep the same retail SKU for its measured child lots. Purchasable units and packaging specifications are protected once referenced. Manufacturer batch and expiry come from the receipt. Single-content splits inherit those known values. Multicomponent child lots leave them unknown until observed because the kit's outer batch and expiry may differ from the contents.

## Transaction and units

The M2 movement ledger remains the quantity authority. Registration posts a debit against the existing retail package lot and one credit per physical component lot in a single product-locked transaction. Each child links through its registration to the parent acquisition lot, receipt, order and original costs. Component cost remains unknown because the package price does not establish each component's cost. The operation accepts whole packages and a client request ID. A repeated request returns the same child identities. The package components are all initialized at the package location.

Grouping and filtering use the exact recorded unit. Mass, volume and package count are distinct. There is no mass-to-volume conversion. Container capacity checks compare nominal volume to known volume using only the exact litre to millilitre scale. A mass amount alone provides no capacity or compatibility determination. Ordinary consumption, transfers, disposal and corrections go through the existing Inventory service. The unpack group can be reversed atomically while every credit is untouched, unopened and unassigned. Independent reversal of an unpack debit or credit is rejected. Reversals preserve the original records and cannot resurrect reversed component lots.

## Physical stock

One measured lot can occupy one identified reusable container. Attachment requires a positive balance at exactly the container's recorded location. An attached lot can be partially consumed. Relocation transfers its full remaining balance and updates the container's location in the same transaction. Release the association once the lot reaches zero to reuse the container. Decanting a measured lot among multiple bottles, merging contents, and formulations are separate workflows. Nominal capacity and documented protection properties describe the container without implying suitability for a substance.

Opening, expiry corrections, batch, condition, observations and assignment are captured in append-only lot metadata history. Remaining amounts always come from the inventory projection.

## Deployment

Compose applies revision `0005`. The migration adds catalogue and metadata tables and preserves the existing catalogue, procurement and stock records. It seeds no chemistry or safety data. Back up before rollout. Once packages have been registered, restore the pre-migration backup for rollback. The migration refuses to drop chemistry metadata when a package registration exists because its immutable inventory entries would lose their supporting provenance.

Manufacturer documentation and optional physical measurements are operator-provided. Batch expiry, opening dates, and physical conditions are recorded when known. Container compatibility, formulations, process recipes and development execution are outside M4.1.
