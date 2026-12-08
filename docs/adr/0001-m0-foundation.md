# M0 application and development foundation

**Status** Accepted

Argent starts as one FastAPI application backed by PostgreSQL. SvelteKit serves the browser interface. Compose builds both services, provisions PostgreSQL, and orders startup.

## Backend boundaries

- `argent.api` owns HTTP routes and Pydantic response contracts.
- `argent.application` is reserved for use cases shared by future interfaces.
- `argent.domain` is reserved for laboratory rules and models.
- `argent.integrations` owns infrastructure adapters. The PostgreSQL adapter provides SQLAlchemy engine setup, ORM metadata, and a connectivity probe.
- The FastAPI factory assembles settings, database access, logging, and the API. Future transports will use the application layer for laboratory operations.

Readiness queries PostgreSQL and reports a generic failure response if the query fails. Liveness only checks the API process. The backend and migration commands emit single-line JSON logs to stderr. The log level is an environment setting.

## Schema and runtime

Alembic owns schema changes. Revision `0001` establishes a baseline recorded in `alembic_version`. There are no laboratory tables in M0. Compose runs the migration as a one-shot service before startup so application processes can start independently of schema changes.

SvelteKit uses its Node adapter. The status page makes a server-side request to the API through the Compose network, which keeps the internal service address out of browser-facing configuration. The page returns an unavailable status if the API request fails or times out.

The backend and frontend image builds use locked application dependencies and run as non-root users. Build inputs use multi-architecture Linux base images for ARM64 and AMD64. Compose uses host-native images and CI defines a smoke job for each architecture.

## M0 limitations

The stack serves local development over loopback HTTP. Authentication, authorization, TLS, deployment secrets management, and backup and restore procedures are deferred. The PostgreSQL development role also initializes the database. A production deployment will need separate migration and runtime privileges.

The readiness endpoint checks PostgreSQL connectivity. The migration startup job and CI schema checks verify the revision separately. The status page shows API liveness and refreshes on request.

Inventory, chemistry, development workflows, Immich, MQTT, MCP, and public publication are outside M0.
