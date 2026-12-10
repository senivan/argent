# Argent

Argent is a self-hosted laboratory information management system for analogue photography. It includes a private product catalogue, barcode identification, purchasing, receiving and an inventory ledger.

## Start from a fresh clone

Install Docker Engine with the Compose v2 plugin, or Docker Desktop, and start Docker. Run these commands from the repository root in a POSIX-compatible shell.

```sh
cp .env.example .env
openssl rand -hex 24
```

Paste the generated value into `ARGENT_DB_PASSWORD` in `.env`, then start the stack.

```sh
docker compose up --build --wait
```

Open <http://127.0.0.1:5173> for the laboratory overview or <http://127.0.0.1:8000/docs> for the API documentation. Change `ARGENT_WEB_PORT` or `ARGENT_API_PORT` in `.env` if the default ports are occupied. Both ports bind to loopback. PostgreSQL is available to containers on the Compose network and keeps its data in a named volume.

```sh
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:8000/ready
docker compose exec backend alembic current --check-heads
docker compose logs -f backend frontend
docker compose down
```

| Endpoint | Response |
| --- | --- |
| `GET /health` | HTTP 200 with `{"status":"ok"}` while the API process can serve requests |
| `GET /ready` | HTTP 200 with `{"status":"ready","database":"up"}` after a PostgreSQL query succeeds |
| `GET /ready` during a database failure | HTTP 503 with `{"status":"unavailable","database":"down"}` |

The laboratory overview reads `/health` from its server on each load. Use `/ready` to verify database access.

## Use the catalogue

1. Open **Catalogue** in the frontend. Create a manufacturer and, for film, a film stock under that manufacturer.
2. Create a product in a category. For film products, open **Film packaging**, select the stock, and enter the format and retail package count.
3. Add a barcode under **Identifiers**, or open **Scan barcode** and look up the code. Review a suggested match when available. Otherwise choose an existing product or create a new one with the code attached.
4. Create a supplier and use **Supplier listings** to record its offer for the product. Price and availability are observations. An observation needs a timestamp with a timezone, and a price needs a currency.

Set a product's status to **Inactive** to retire it. Its record and barcode remain available.

### Resolve unknown barcodes

Argent includes verified references for HARMAN Switch Azure in 35 mm and 120. Select **Add to catalogue** to apply the suggested retail SKU and barcode. Argent reuses a matching manufacturer, film stock or manufacturer SKU and creates any missing records together. New film products use roll units and individual tracking.

Set `ARGENT_BARCODE_UPCITEMDB_ENABLED=true` in `.env` and recreate the backend to enable optional lookup for unmatched codes. Argent sends only the scanned barcode. A unique exact match can prefill a product name. Provider coverage and rate limits apply. [UPCitemdb trial limits](https://www.upcitemdb.com/wp/docs/main/development/plan/)

### Scan with a camera

On the workstation, open the [local scan page](http://127.0.0.1:5173/catalogue/scan), select **Start camera**, and grant permission. If permission is blocked, check both the site's camera permission and the operating system's camera permission for the browser. The decoder prefers a rear camera when available. Use **Enter barcode manually** if the camera cannot read the code.

If Arc leaves the request waiting without a prompt, open the site controls beside the address, choose **All Site Settings**, set **Camera** to **Allow** for the Argent site, and reload the page.

Phone camera access requires a secure browser context. For phone access, put the frontend behind a private, access-controlled HTTPS reverse proxy with a certificate trusted by the phone. Forward it to the frontend's loopback port and set `ORIGIN` in `.env` to the proxy's exact HTTPS origin before recreating the frontend. Localhost on the same device is also a secure context, but plain HTTP to a workstation's LAN address generally does not enable the camera. The backend and database can stay private on their existing network bindings. [Browser camera requirements](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia#privacy_and_security)

The catalogue has no application-level sign-in. Keep the Compose ports on loopback and restrict access at the proxy or through a private network before using a phone.

## Purchasing and stock

1. Create suppliers and products in the catalogue. Under **Inventory → Storage locations**, add the locations that can receive stock.
2. Under **Purchasing**, create a draft from the catalogue, enter agreed prices and place the order. Set payment status separately.
3. Open the order and record a delivery. Received, accepted, rejected and outstanding quantities appear separately. Enter a destination for each accepted tracked item. You can scan an existing product to select its outstanding order items.
4. Open **Inventory** to inspect lot quantities, acquisition costs and movement history. Use **Register existing stock** for items you already own. Transfer or adjust available stock from the balance or lot history. Use a reversal to correct a recorded movement.
5. Open **Expenditure** for supplier, category or monthly commitments, grouped by currency.

Individually tracked receipts appear as pending instance registration. The stock screen distinguishes them from available stock. Reports and acquisition costs are described in the [M2 architecture decision](docs/adr/0003-procurement-and-inventory.md).

## Track physical film

Configure a refrigerator or cabinet under **Inventory → Storage locations**. For refrigerator inventory, use the location type `refrigerator` or `fridge`. Add its numbered tray positions and exposed-film pods under **Film → Containers**, and register a compatible camera under **Film → Cameras**.

1. On an outstanding purchase order, use **Scan a product** and scan the manufacturer's barcode or enter it manually. Receive the accepted quantity in retail packages. Individually tracked roll-film SKUs create one physical roll per item in each accepted package.
2. In the receipt, choose **Place physical rolls**. Open a specific roll and confirm a numbered tray position or direct location. **Film → Refrigerator** includes rolls in the refrigerator's child locations.
3. From a camera, choose **Select a roll to load**. Scan a product to narrow the results or select a roll by its storage position. Confirm the roll and intended exposure index. Expiration dates guide ordering and the selection stays with the operator.
4. Finish shooting from the loaded camera or roll, record known exposure details, and choose a numbered pod or other location. The exposed-film queue shows age where known and supports manual processing priority.
5. Record external development from the roll. Configure binder sleeves under **Film → Negative archive**, then add the roll's archival positions with any known strip and frame ranges. The roll detail retains assignments, storage intervals, lifecycle events and archive positions.

Use **Register existing film** for rolls already on hand. For a pending M2 film lot, open **Review film lot** from Inventory and verify the historical package contents before reconciliation. Upgrade to Alembic `0004` with `docker compose up --build --wait`. See the [M3 architecture decision](docs/adr/0005-film-lifecycle.md) for the inventory model and migration limits.

## Track photographic chemistry

Open **Chemistry** from the sidebar or **Chemical stock** from Inventory on mobile. Use **Specify a catalogue product** to attach chemical metadata to an existing quantity-tracked SKU. Set the SKU unit to `package` for kits and concentrates sold by the bottle. Use `g`, `kg`, `mL` or `L` for directly measured stock. Register each kit component as its own measured SKU and enter the quantity in one retail package.

1. Purchase and receive the commercial SKU through Procurement. The receipt links to the chemical lot.
2. Open the lot and select **Register package contents**. Confirm the number of whole packages and their storage location. Each physical component gets its own measured inventory lot and retains a link to the parent purchase lot.
3. Register a reusable container with a handwritten identifier under **Storage containers**. On a measured lot, record its opening date, manufacturer batch, condition, and container where known. The whole lot must be at that container's location.
4. Use **Transfer, consume or adjust** on the lot to record stock movements. Use existing movement history to correct ordinary entries. To undo an unopened and otherwise untouched package registration, use the grouped reversal on a component lot.

Manufacturer SDS and technical URLs are recorded separately from operator notes. Optional composition claims require a published source. Both chemistry views reuse the catalogue barcode scanner. Phone camera access has the same [HTTPS requirements](#scan-with-a-camera) as the catalogue scanner.

Update the application with `docker compose up --build --wait` to apply Alembic revision `0005`. Existing balances carry forward through the migration. See the [M4.1 architecture decision](docs/adr/0006-chemical-catalogue-and-inventory.md) and [verification results](docs/verification/m4.1/README.md).

## Prepare and track working solutions

1. Under **Chemistry → Formulations**, create a formulation and publish a version. Choose a measured, quantity-tracked chemistry SKU for the output and specify the ingredient order, reference batch size and sources. A published version stays fixed for the preparations that reference it.
2. Open the version and calculate the intended quantities for your batch size. For final-volume preparation, the calculator displays the top-up target. Record the actual quantity withdrawn and the measured or reported yield separately.
3. Select the actual ingredient lots and an empty chemistry container, then confirm the preparation. The ingredient withdrawals and prepared lot commit together.
4. Open **Chemistry → Prepared solutions** to inspect provenance, record use, transfer bottles, replenish or dispose. Processing capacity is a separate estimate based on a recorded definition and source.

Run `docker compose up --build --wait` to apply Alembic revision `0006`. See the [M4.2 architecture decision](docs/adr/0007-formulations-and-working-solutions.md) and [verification results](docs/verification/m4.2/README.md).

## Develop and validate

Install Python 3.14, [uv](https://docs.astral.sh/uv/getting-started/installation/) and Node.js 24 LTS for host-side development. CI uses the commands below and smoke-tests Compose on Linux AMD64 and ARM64. Compose builds the same Dockerfiles on both architectures.

Run backend checks from `backend/`.

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

The PostgreSQL integration tests require a disposable PostgreSQL 17 database. The test user needs schema creation permission for the isolated concurrency tests. Set `ARGENT_TEST_DB_NAME`, `ARGENT_TEST_DB_USER`, `ARGENT_TEST_DB_PASSWORD`, `ARGENT_TEST_DB_HOST` and `ARGENT_TEST_DB_PORT` for that database before running pytest. The tests run Alembic and roll back their writes. CI starts a dedicated test database. Without a test database password, pytest skips the PostgreSQL integration tests and still runs the unit tests.

Run frontend checks from `frontend/`.

```sh
npm ci
npm run lint
npm run format:check
npm run check
npm test
npm run build
```

Use `uv run ruff format .` and `npm run format` to apply formatting. After changing code used by Compose, rebuild with `docker compose up --build --wait`. For live reload, run the frontend on the host while Compose serves the backend.

```sh
# From frontend/. Match the configured Compose API port.
ARGENT_API_BASE_URL=http://127.0.0.1:8000 npm run dev -- --port 5174
```

For backend live reload, point the host process at a local PostgreSQL database. Export the database settings for that instance, then run these commands from `backend/`.

```sh
uv run alembic upgrade head
uv run uvicorn argent.main:create_app --factory --reload --port 8001 --no-access-log
```

## Visual foundation

The workspace follows the operating system theme by default. Use the Theme control to select Archive (light) or Instrument (dark). The choice is saved in the current browser. The desktop sidebar collapses to an icon rail. On mobile, Scan opens the barcode scanner directly from bottom navigation.

When using the host-side Vite development server, open `/design` at the Vite address. For example, with Compose already on port 5173, run `npm run dev -- --port 5174` from `frontend/` and open <http://localhost:5174/design>. The showcase uses in-memory examples. The production Compose frontend returns HTTP 404 for this route.

[Design specification](DESIGN.md) · [Visual foundation ADR](docs/adr/0004-argent-visual-foundation.md) · [Verification and screenshots](docs/verification/m0.1/README.md)

## Configuration

Compose reads `.env` at the repository root and passes the relevant settings into each service. For host-side commands, export the variables in the shell.

| Variable | Purpose |
| --- | --- |
| `ARGENT_DB_PASSWORD` | Required PostgreSQL password. Keep the value in the ignored `.env` or set it through the environment. |
| `ARGENT_DB_NAME`, `ARGENT_DB_USER` | Database and role names. Both default to `argent`. |
| `ARGENT_DB_HOST`, `ARGENT_DB_PORT` | PostgreSQL connection target. Compose uses `db:5432`. The host-side defaults are `127.0.0.1:5432`. |
| `ARGENT_LOG_LEVEL` | Backend and migration log level. Defaults to `INFO`. |
| `ARGENT_API_PORT`, `ARGENT_WEB_PORT` | Compose host ports. Default to `8000` and `5173`. |
| `ARGENT_API_BASE_URL` | SvelteKit server-side API URL. Compose provides `http://backend:8000`. Host-side development defaults to `http://127.0.0.1:8000`. |
| `ORIGIN` | Exact frontend origin for SvelteKit form submissions. Compose defaults to `http://127.0.0.1` with the configured web port. Set it explicitly when using a different hostname or HTTPS. |

The database image uses its role, database name and password settings when it first initializes the volume. Update existing roles or databases in PostgreSQL before changing those values for an initialized volume.

## Migrations

The one-shot `migrate` service runs `alembic upgrade head` after PostgreSQL starts. A fresh backend starts after the migration completes successfully. To rerun migrations explicitly or compare the schema with SQLAlchemy metadata, use the following commands from the repository root.

```sh
docker compose run --rm --build migrate
docker compose exec backend alembic current --check-heads
docker compose exec backend alembic check
```

For future schema changes, register the new ORM models in `backend/migrations/env.py` so their metadata is visible to Alembic. Generate revisions on the host against a PostgreSQL development database with `uv run alembic revision --autogenerate -m "describe the change"` from `backend/`. Review and test each revision before applying it.

See the [M0 architecture decision](docs/adr/0001-m0-foundation.md) for the development foundation and the [M1 catalogue decision](docs/adr/0002-product-catalogue.md) for identifier rules and API behaviour.

## Development recipe library

Open **Chemistry → Development recipes** to create an identity and draft ordered processing steps. Apply version metadata and ordered builder steps before saving the draft document. Advanced source, agitation, compatibility and equipment fields are editable in the typed JSON document. Publish to freeze the process, or copy a version into a new draft. Lifecycle changes retain prior content.

Run `docker compose up --build --wait` to apply migration `0007`. See [ADR 0008](docs/adr/0008-development-recipes.md) for publication rules and current limitations.

## Execute a development batch

Open **Chemistry → Development batches**, select a published recipe and exposed rolls, choose a tank, and assign actual prepared solutions by step. Record known tank constraints with their source. Confirm manual review of unknown compatibility before planning and starting.

Start and complete each step explicitly. Starting a step confirms its selected physical solution usage. Reusable chemistry records processing usage. One-shot mode consumes the entire remaining solution. Record temperatures, agitation, deviations and observations as they occur. Reloading restores persisted execution history and elapsed time.

After recording all step completions, choose the actual outcome and confirm finalisation. A confirmed developed outcome updates the participating rolls. Aborting preserves usage already recorded. Roll detail links to batch history.

Apply migration `0008` with `docker compose up --build --wait`. See [ADR 0009](docs/adr/0009-development-batch-execution.md) and [M4.4 verification](docs/verification/m4.4/README.md).

## Frames and Immich

Open a roll's **Frame contact sheet** to register known positions such as `12A` or a strip position. Frame detail supports existing Immich asset association, role selection, provenance and original ingestion.

Configure `ARGENT_IMMICH_URL`, `IMMICH_API_KEY`, `ARGENT_MEDIA_TOKEN` and `ARGENT_MEDIA_PASSWORD` in `.env`. The URL is the canonical server origin without `/api`. Use independently generated random values for the media token and operator password. The password signs into `/photography/login`. The bearer token stays between servers and the Immich key stays in the backend.

The adapter verifies Immich v3.4.2. The key requires `user.read`, `asset.read`, `asset.view` and, for uploads, `asset.upload`. Diagnostics are linked from the contact sheet. Run `docker compose up --build --wait` to apply migration `0009` and recreate services after configuration changes.

Pending and failed originals remain in `media_staging` until checksum verification succeeds. Preserve this volume across upgrades and avoid `down --volumes` while ingestion is pending or failed. Retry from frame detail. Uploading requires explicitly reported file creation and modification timestamps.

Detaching an Argent association retains the Immich asset. Preview requests recheck upstream access. Keep earlier application modules within their documented private development boundary until application-wide authentication is configured.

See [ADR 0010](docs/adr/0010-photographic-frames-and-immich.md) and [verification results](docs/verification/m5.1/README.md) for contract sources and limitations.
