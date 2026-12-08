Argent — Agent instructions
1. Project purpose
Argent is a self-hosted photographic laboratory information management system (LIMS) for analogue photography. It manages the complete photographic lifecycle from procurement to physical negative archival, with structured photographic and chemical provenance, repeatable processes and integration with an existing digital photographic archive.

Long-term scope includes laboratory instrumentation, experimental analysis, MCP access and selective public photographic publishing. The immediate goal is a usable private laboratory workspace, not a commercial SaaS platform.
2. Required reading and scope
- Read this file and root DESIGN.md before modifying the application, especially any frontend code.
- Inspect the current repository, relevant README files, migrations, tests and existing architecture decision records (docs/adr/) before implementation.
- The current task/milestone defines implementation scope. Do not implement later milestones merely because they are described here.
- Follow existing sound conventions. Do not silently change architectural invariants or visual identity. Record justified architectural changes in ADRs; escalate material conflicts rather than improvising incompatible designs.
- Preserve unrelated changes and existing user data. Do not perform destructive database operations, reset real data or overwrite unrelated work without explicit permission.
3. Architecture and deployment
- Modular monolith with explicit domain, application and integration boundaries.
- Python, FastAPI, SQLAlchemy 2, Alembic and Pydantic backend.
- PostgreSQL database; migrations are the authoritative schema history.
- SvelteKit and TypeScript frontend; responsive PWA direction.
- Docker Compose deployment; ARM64 and AMD64 compatibility.
- Raspberry Pi 5 primary deployment target; macOS development and photographic processing workstation.
- Immich is the sole permanent digital photographic media archive. MQTT/Mosquitto for future telemetry; MCP for future structured access.
Keep domain rules in shared application/domain services, not route handlers or UI components. REST, future MCP and public interfaces must use these same rules. Isolate external systems behind adapters. Keep module boundaries meaningful; avoid generic frameworks, premature abstractions, microservices, Redis, Celery and Kubernetes without a demonstrated requirement and explicit agreement.

Use environment-based configuration, structured logging, health/readiness checks and documented deployment commands. Keep secrets out of repositories, logs, browser bundles and test fixtures. No public exposure of private services by default.
4. Data and domain invariants
- Use structured, typed fields and relationships for technical metadata. Free-text notes complement, not replace, structured data.
- Distinguish manufacturer, film stock/emulsion, purchasable product/SKU, retail package and individual physical roll. Account for multipacks.
- Manufacturer barcodes identify products, not individual rolls. Preserve leading zeroes, validate applicable checksums, support identifier namespaces and reject ambiguous mappings.
- Use stable internal UUIDs and readable physical identifiers where useful. Custom printed barcode labels must not be required for core workflows.
- Use exact numeric representations for money and inventory quantities. Record currency and units explicitly.
- Distinguish ordered, received, accepted, rejected, available and consumed quantities. Preserve actual acquisition prices separately from observed supplier prices.
- Inventory movements and lifecycle changes are transactional and auditable. Protect against concurrency conflicts, duplicate requests and negative balances. Use explicit reversals or corrections rather than silently editing historical movements.
- Physical instances determine availability for individually tracked products; fungible stock is quantity-based. Any projected balances must agree with authoritative records. Do not maintain competing stock authorities.
- Film identity persists from receipt through exposure, processing and archival. Loading a camera removes the roll from available unexposed inventory, not from physical history.
- Camera assignments and container occupancy enforce compatibility, exclusivity and capacity. Support partially exposed film being unloaded and reloaded.
- Track roll condition, camera assignment, storage, development, digitisation and physical archival as separate concerns. Do not force them into one rigid linear state machine. Physical archival may precede scanning.
- Storage locations are hierarchical and acyclic. Reusable containers have stable identities and occupancy histories. Record storage intervals for later environmental correlation.
- Exposed-film preservation takes priority over storage convenience. Track known exposure times, storage intervals and processing priority. Do not invent universal safe-storage deadlines, degradation models or container protection claims.
- Support existing material and external development records without manufacturing fictional procurement, exposure or processing history. Unknown data remains unknown.
- Distinguish development recipes and immutable recipe versions from actual executed batches. Preserve actual process parameters, deviations and historical records.
- Use explicit deactivation for referenced catalogue objects where appropriate. Avoid destructive removal of historical procurement, inventory, exposure and process records.
- Use timezone-aware timestamps for events; distinguish date-only or approximate observations from precise timestamps. Do not invent precision.
Full event sourcing is not required. Conventional relational state plus append-only audit records is the baseline. Document the chosen authoritative model and transaction boundaries.
5. Media, integrations and privacy
- Immich owns permanent photographic media: originals, scanner captures, masters and selected interpretations as appropriate. Do not introduce a competing permanent media archive.
- Argent owns structured laboratory provenance and references media by stable external identifiers. Temporary processing files and explicitly scoped derivative caches are not alternate permanent archives.
- Future upload operations must verify success before deleting temporary originals, handle retries safely and preserve provenance. Do not assume unsupported external API capabilities; verify against the deployed version.
- Keep Immich API credentials server-side. Retrieve authorised previews through the backend adapter.
- All records and media are private by default. Public content requires explicit publication objects and allowlisted access. Never expose arbitrary private assets through public identifiers or proxy endpoints.
- Implement and enforce authentication/authorisation appropriate to deployment before exposing real records outside a trusted development environment. Do not treat network location or hidden navigation as access control.
- Future environmental telemetry must distinguish measured, calculated, missing and stale values. No fabricated sensor readings.
- Future MCP access should begin read-only; any write capability must be narrowly scoped, authorised and audited. Do not permit uncontrolled AI operation of laboratory equipment.
6. Frontend and visual identity
Root DESIGN.md is the authoritative visual specification. Follow it for every milestone, not just initial scaffolding.
- Reuse semantic tokens, IBM Plex typography, Lucide icons, shared accessible components and standard list/detail layouts.
- Support light and dark themes and mobile physical workflows. No desktop-only design disguised as responsiveness.
- Prefer operational tables and responsive record lists over generic card dashboards. Use meaningful data, not ornament.
- No generic AI/SaaS purple gradients, glassmorphism, glowing cards, excessive rounding, fake film grain or decorative interface effects.
- Use colour for semantic meaning, ensure adequate contrast, provide keyboard access, visible focus and clear loading/error/empty states.
- Only expose implemented modules and actions. Do not add nonfunctional future-feature navigation or success states disconnected from the backend.
- Manufacturer barcode scanning must have manual fallback and clear camera-permission/HTTPS failure handling when implemented.
- Do not invent photographs, stock counts, measurements or process records in production. Clearly label synthetic development fixtures and isolate them from real data.
- Validate both themes and representative mobile/desktop layouts where browser tooling is available; never claim visual testing based only on compilation.
7. Engineering discipline
- Prefer straightforward, maintainable, typed implementations with explicit database constraints and API contracts.
- Use Alembic migrations for schema changes; do not rely on automatic schema creation in production.
- Keep business operations atomic. Use database constraints and appropriate transaction/locking strategies, not only frontend validation.
- Design retryable operations to avoid duplicate receipts, stock movements and lifecycle events. Preserve useful error context without leaking secrets.
- Add tests for new behaviour, including invalid transitions, permissions where relevant, rollback, idempotency and concurrency. Use PostgreSQL-backed integration tests for PostgreSQL-specific behaviour.
- Maintain dependency lockfiles and document commands. Avoid unnecessary dependencies; justify meaningful additions.
- Do not fabricate chemical specifications, laboratory measurements, validated recipes or test results. Verify external technical claims when required and distinguish experimental assumptions from observations.
- Record significant decisions in docs/adr/; keep setup instructions and milestone documentation current.
- Do not commit credentials, real private laboratory data or unlicensed assets. Retain required third-party licence notices.
- Do not claim a task is complete when checks could not be run. Report blockers and partial verification explicitly.
8. Milestone roadmap
Milestone	Scope
M0	Repository, backend/frontend skeleton, PostgreSQL, migrations, Compose, CI, health checks
M0.1	Shared visual foundation, themes, primitives, responsive shell, component showcase
M1	Product catalogue, film stocks, manufacturers, suppliers, barcode identification
M2	Procurement, partial receiving, transactional inventory, storage hierarchy, expenditure
M3	Individual rolls, cameras/equipment, exposure, containers, external development, physical archive
M4	Chemistry inventory, formulations, versioned recipes and development batches
M5	Immich integration, digitisation and photographic provenance
M6	Environmental sensors and telemetry
M7	MCP interface
M8	Operational workflow refinement
Later	Public gallery/journal, experimental analytics and validated automation


This roadmap establishes boundaries, not authorisation to implement all features. M0.1 should precede or coordinate with domain UI work. M1–M3 integrate incrementally; especially avoid incompatible inventory models between M2 and M3. If a prerequisite is incomplete, document it and resolve only what is necessary for the assigned task.
9. Definition of done
For each task:
1. Inspect the baseline and establish the relevant constraints.
2. Implement the assigned scope, including migrations and integration changes where required.
3. Reuse shared design and domain primitives.
4. Add tests for critical invariants and failure modes.
5. Run relevant tests, lint, formatting checks, type checks and builds using the repository's actual tooling.
6. For UI work, inspect responsive layouts, themes, keyboard interactions and representative states; capture screenshots if available.
7. Update documentation and ADRs for significant changes.
8. Report changed areas, migration/setup requirements, actual verification results, unverified behaviour, blockers and any decisions made without explicit guidance.
Do not substitute a confident summary for evidence. A passing build is not proof of correct domain behaviour, accessibility or visual quality.
