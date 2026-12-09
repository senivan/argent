# M4.2 verification

- An isolated PostgreSQL database migrated through revision `0006`. Alembic reported no schema drift. The full PostgreSQL suite passed 56 tests, including scaling, explicit dilution notation, immutable publication, preparation rollback, exact units, repeat use, transfer, disposal, replenishment and stock on hold.
- Ruff lint and format checks passed. Svelte reported zero errors and warnings. ESLint, Prettier, all 16 Vitest tests and the SvelteKit production build passed.
- An isolated Docker Compose stack started with PostgreSQL, migration, API and frontend services. Headless Chromium with a Pixel 7 viewport created a formulation, published and reopened its revision, calculated the intended batch, saved separately measured quantities, recorded reuse, transferred the lot to another bottle and withdrew a partial amount. Browser fixtures were synthetic and isolated.
- The existing local Compose stack was rebuilt and upgraded to revision `0006`. The readiness endpoint reported the database up.
- The formulation list, calculator, preparation form, solution list and detail fit at 320, 390, 768 and 1440 CSS pixels in both themes. The calculator input received keyboard focus. No page errors were reported during the mobile workflow. Browser verification used Chromium emulation.

| Theme | Desktop preparation | Mobile solution history |
| --- | --- | --- |
| Archive | [Screenshot](archive-desktop-preparation.png) | [Screenshot](archive-mobile-solution.png) |
| Instrument | [Screenshot](instrument-desktop-preparation.png) | [Screenshot](instrument-mobile-solution.png) |
