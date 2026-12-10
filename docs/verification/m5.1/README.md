# M5.1 verification

The PostgreSQL suite passed 73 tests after migration through 0009. Alembic reported no schema drift. Coverage includes frame identity and nonsequential positions, multiple assets, inaccessible assets, media API access checks, private previews, failed upload retries, checksum mismatch retention, duplicate reconciliation and the v3.4.2 multipart contract.

Ruff lint and formatting passed. Svelte reported zero errors and warnings. ESLint, Prettier, 17 frontend tests including signed-session checks, and the production build passed.

## Live Immich verification

The configured server reported v3.4.2. The configured backend key authenticated successfully. These checks passed from the running Argent backend container. No live photographs were associated automatically and no test originals were uploaded to the live archive. Live asset-specific preview and upload verification remains operator-driven.

## Isolated browser verification

A local mock implemented the inspected Immich contract and served an explicitly synthetic calibration checkerboard. The isolated database contained synthetic film and frame records. Chromium exercised incorrect and correct private login, physical frame registration, asset association, authorised preview retrieval and upload reconciliation. Neither the mock API key nor the backend bearer token appeared in rendered HTML.

Both themes were captured at 390 and 1440 pixels. The password field received keyboard focus. Browser emulation does not establish full accessibility conformance or real-phone behaviour.

| Theme | Mobile contact sheet | Desktop contact sheet | Mobile frame | Desktop frame |
| --- | --- | --- | --- | --- |
| Archive | [Image](archive-390-contact-sheet.png) | [Image](archive-1440-contact-sheet.png) | [Image](archive-390-frame.png) | [Image](archive-1440-frame.png) |
| Instrument | [Image](instrument-390-contact-sheet.png) | [Image](instrument-1440-contact-sheet.png) | [Image](instrument-390-frame.png) | [Image](instrument-1440-frame.png) |

The local stack upgraded to revision 0009. Its live staging directory was empty following verification. Separate media token and operator-password values were generated in the ignored local environment file. IMMICH_API_KEY remains backend-only.

Current limits include one primary project per frame, creation-time frame metadata, API-only calibration-object workflows, manual ingestion, an exact v3.4.2 contract gate and a default 512 MiB upload request limit. The access boundary protects the new photographic workspace. Earlier modules retain their documented private-development access model.
