# M1 product catalogue and identification

**Status** Accepted

The catalogue is a module in the existing FastAPI application. The domain module defines catalogue types and barcode rules. The application service owns writes, hierarchy validation, identifier association, and catalogue queries. SQLAlchemy maps the PostgreSQL tables in the integration layer. SvelteKit server loads and form actions use the same catalogue REST endpoints as other callers.

## Product and film records

A product represents one purchasable SKU. A film stock represents an emulsion, identified independently of format and packaging. A product can have one film extension, which references one stock and adds the format, optional exposure count and length in millimetres, and the number of rolls or sheets per package. Several products can share a film stock. A product's manufacturer is optional and can differ from the emulsion manufacturer for a rebranded product.

Revision `0002` adds the catalogue tables and seeds the eight requested root categories. Categories can have parents and can be added or reparented without schema changes. Category writes are serialized in PostgreSQL to prevent ancestor cycles across concurrent requests. Foreign keys restrict removal of referenced records.

Supplier listings belong to a supplier and product pair and store the latest observed price and availability. Decimal prices are paired with a three-letter currency code. Observations require a timezone-aware timestamp. A listing's supplier and product are fixed once created. No price or availability observations are seeded.

## Identifier namespaces

- EAN-8, EAN-13, UPC-A and GTIN-14 values are ASCII strings. The domain validates the GS1 check digit. A single unique, zero-padded 14-digit lookup key prevents different UPC, EAN or GTIN representations of one code from pointing to different products. Responses preserve the identifier's original digits. [GS1 Tag Data Standard](https://ref.gs1.org/standards/tds/)
- Manufacturer SKUs are scoped to a manufacturer. A product's primary manufacturer SKU is one of those identifiers. Clearing or replacing it leaves the previous SKU as an alias until explicitly removed. To move a product to another manufacturer, clear its primary SKU and remove its manufacturer aliases first.
- Retailer SKUs are scoped to a supplier. Saving a listing with a SKU associates that code with its product in the same transaction. The previous SKU remains an alias after a listing update. The current listing SKU can be removed after it has been cleared or changed on the listing.
- Internal identifiers are scoped to a named namespace, which defaults to `argent`. Non-barcode values are case-sensitive. Country and currency codes are checked for their expected uppercase shape.

Valid unassigned barcodes return an HTTP 200 response with `status: "unresolved"`. Assigned codes return `status: "resolved"` with the product. Barcode associations remain searchable when a product is inactive. New-product creation accepts identifiers in the same transaction, so a concurrent barcode claim fails the entire creation. Existing products can be deactivated and reactivated. Identifier removal is available for corrections.

The scanner opts into suggestions with `?suggest=true` on barcode lookup. The order is the private catalogue, verified film references bundled with the backend, and optional UPCitemdb lookup. Suggestions do not write to the catalogue. Confirmation of a verified film reference uses `POST /catalogue/barcodes/{barcode}/import` to reuse a matching manufacturer, film stock or manufacturer SKU and save the barcode in one transaction. The starter film references cite the distributor's packaging data and the manufacturer's film datasheet. UPCitemdb suggestions are limited to a unique exact GTIN match and provide a name and reported brand for review. The integration is off by default and has a two-second request timeout.

## API and limits

The catalogue routes live under `/catalogue`. Manufacturers, suppliers, categories, film stocks, products and supplier listings support list, create, detail and replace operations. Lists use `q` for search and `limit` and `offset` for pagination, with filters appropriate to each resource. See the FastAPI OpenAPI page at `/docs` for the typed contracts. Barcode lookup accepts a numeric code at `GET /catalogue/barcodes/{barcode}`.

Camera decoding runs locally in the browser. Only the decoded string is sent for catalogue lookup. Camera access requires a secure context and permission, and the manual entry path works without the camera. A trusted HTTPS reverse proxy and private access controls are deployment responsibilities.

M1 records catalogue observations and product identities. Purchasing, inventory balances, physical rolls, chemical formulations, development recipes, automatic supplier fetching, and public access remain outside the milestone. The catalogue uses on-demand search and paginated queries, and the frontend loads reference choices into form selectors. A downgrade to M0 drops the catalogue tables and their data.
