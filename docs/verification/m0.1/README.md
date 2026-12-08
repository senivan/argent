# M0.1 verification

## Screenshots

The screenshots show the development-only showcase and its synthetic fixtures. Desktop captures include the full page. The mobile captures show the 390 × 844 viewport and its bottom navigation.

| Theme | Desktop | Mobile |
| --- | --- | --- |
| Archive | [1440 px](archive-desktop.png) | [390 px](archive-mobile.png) |
| Instrument | [1440 px](instrument-desktop.png) | [390 px](instrument-mobile.png) |

## Automated results

| Check | Result |
| --- | --- |
| Frontend Vitest | 16 passed across three files, including three theme tests |
| ESLint and Prettier | Passed |
| Svelte and TypeScript | Zero errors and warnings |
| SvelteKit production build | Passed |
| Backend pytest against disposable PostgreSQL 17 | 32 passed |
| Compose smoke | Frontend healthy, backend ready with PostgreSQL up, and Alembic `0003` at head |
| Showcase isolation | Development route rendered. Production returned HTTP 404 for `/design`. The data endpoint returned a SvelteKit error payload without fixture data. |

## Chromium checks

- Checked reflow and a single primary navigation at 1440, 768, 390 and 320 CSS px across 11 routes. Checked the showcase at 200% browser zoom, which reduced the layout viewport from 1440 to 720 CSS px without horizontal overflow. Also tested 200% root text scaling.
- Exercised live system theme switching, explicit theme persistence across reloads, return to System, and font loading.
- Used the keyboard to check the skip link, visible focus, sidebar toggle, dialog navigation and Escape focus restoration. Exercised search, pagination, selection, notifications, the storage slot list and disabled slots.
- Confirmed mobile record lists, a full-width drawer, and one-tap access to the scanner with its manual input present. Submitted an unassigned barcode and confirmed the unresolved result. Opened an existing catalogue category, entered edit mode, and discarded without writing any data.
- Checked 36 computed token pairs per theme. The minimum tested ratios were 4.76:1 for normal text and 3.53:1 for borders or focus in Archive, and 4.76:1 and 3.50:1 respectively in Instrument. The pairs included base and interactive surfaces, status foregrounds and backgrounds, default and interactive filled actions, disabled text and control borders.

## Limitations

Browser verification used Chromium on macOS and simulated phone layouts. Physical camera hardware, Safari, Firefox, screen readers and full WCAG 2.2 AA conformance were outside the verification. The contrast check covers the listed token pairs and does not audit browser-native controls. The verification exercised the real database read paths and ran transactional tests against a separate PostgreSQL instance. The showcase fixtures stayed in memory.
