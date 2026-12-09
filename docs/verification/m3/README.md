# M3 verification

The browser run used an isolated Compose stack and synthetic catalogue, camera, storage and archive records. It did not seed the local development database. Chromium used Pixel 7 emulation and a simulated video stream containing a manufacturer-format UPC. Physical phone camera permissions and image quality were not tested.

The mobile run placed an order, resolved a barcode with the simulated camera, received one three-pack and placed a specific roll by selecting a visual tray slot. It then started from the camera list, entered the barcode manually, selected the physical roll, assigned an intended EI and project, unloaded with an actual EI to a numbered pod, found the roll in the exposed-film queue, recorded external development with unknown details left blank, and archived strips across two sleeves. The final roll history contained acquisition, storage, loading, unloading, development and archive events. Desktop keyboard focus and layout reflow across nine routes were checked in both themes at 320, 390 and 768 CSS px.

| Theme | Desktop roll history | Mobile storage |
| --- | --- | --- |
| Archive | [Screenshot](archive-desktop-roll.png) | [Screenshot](archive-mobile-storage.png) |
| Instrument | [Screenshot](instrument-desktop-roll.png) | [Screenshot](instrument-mobile-storage.png) |

[Mobile development queue](archive-mobile-queue.png)

## Automated checks

- Backend baseline at Alembic `0003` passed all 32 tests. M3 passed all 43 tests against disposable PostgreSQL 17.
- Alembic upgraded an empty database through `0004`. `alembic check` reported no model/schema differences.
- Backend Ruff lint and format checks passed. Frontend Vitest passed all 16 tests. ESLint, Prettier, Svelte diagnostics and the production build passed.
- PostgreSQL integration coverage includes multipack counts, partial reload, concurrent camera use and container capacity, receipt and unload rollback, retry safety, existing-film registration, inventory projection, equipment registration, storage transfers, external development, and multiple archive sleeves. The application and deployment decisions are in [ADR 0005](../../adr/0005-film-lifecycle.md).
