# M4.1 verification

| Check | Result |
| --- | --- |
| M3 baseline at Alembic `0004` | 43 PostgreSQL-backed tests passed |
| M4.1 at Alembic `0005` | 50 PostgreSQL-backed tests passed |
| Schema comparison | Alembic reported no pending operations after a fresh upgrade |
| Backend lint and formatting | Ruff passed |
| Frontend tests | 16 passed |
| Frontend lint, formatting, type check and production build | Passed |

The chemistry tests cover exact unit compatibility, partial consumption, receipt provenance, separately measured kit components, a packaged concentrate with its original purchasing unit, bottle capacity and full-container movement, grouped corrections, retry safety, and rollback. A database trigger in an isolated test schema rejects the second component write. The test verifies that the parent debit and the earlier component credit are rolled back. The downgrade test checks that package registrations and their provenance remain intact when rollback to `0004` is refused.

Chromium ran against an isolated Compose stack with synthetic data. The mobile workflow configured a kit, scanned a barcode from a simulated camera, received a package, registered its two component lots, recorded opening and a handwritten bottle identifier, and consumed 25 mL through Inventory. The liquid lot and bottle both showed 225 mL remaining. The run also checked manual barcode lookup, keyboard focus, and no page overflow across six chemistry views at 320, 390 and 768 CSS px in both themes. Physical phone camera hardware and other browser engines were outside this verification.

| Theme | Desktop lot detail | Mobile storage |
| --- | --- | --- |
| Archive | [Screenshot](archive-desktop-lot.png) | [Screenshot](archive-mobile-storage.png) |
| Instrument | [Screenshot](instrument-desktop-lot.png) | [Screenshot](instrument-mobile-storage.png) |

See [ADR 0006](../../adr/0006-chemical-catalogue-and-inventory.md) for the stock authority, migration and remaining workflow limits.
