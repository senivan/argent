# M0.1 Argent visual foundation

**Status** Accepted

## Repository review

The M0 frontend depended on an API health probe and had one fixed light theme. M1 and M2 added working catalogue, scan, purchase, receiving and stock routes using a shared narrow wrapper, editable catalogue records and a mix of stacked lists and tables. Against `AGENTS.md` and `DESIGN.md`, the main gaps were tokenised colour, Plex typography, a responsive workspace, reusable semantic primitives, read-only catalogue views and visual verification. The routing, server-side API access and transactional backend fit the updated engineering requirements.

## Decisions

- Semantic CSS properties in `frontend/src/lib/ui/tokens.css` define Archive and Instrument. An early document script applies the system or stored preference before first paint. The header control switches immediately, follows system changes while in System mode and persists explicit choices in browser storage.
- Fontsource packages provide local IBM Plex font assets. Lucide components provide interface icons. Package licences are served with the frontend. Operational typography uses Sans and Mono. Serif is available for future editorial layouts.
- Use a collapsible desktop sidebar, compact icon rail and five-item mobile navigation with direct access to the existing scanner. The overview reads live incoming order and lot-location balance data and retains the backend health probe. Stock balance counts describe lot-location rows and do not imply an available item count.
- Shared Svelte components wrap native form controls, tables and modal dialogs. Desktop catalogue, procurement and stock lists keep URL-based filters and pagination. Mobile lists use the same records. Existing catalogue records open in a viewer with an explicit editor. Existing form actions and backend validation remain authoritative.
- Darken Archive secondary text from `#696D68` to `#60645F` and the control border from `#858982` to `#787D76`. The original secondary text measured as low as 4.16:1 on pressed surfaces and the original border measured 2.99:1 on hover. The revised values measured at least 4.76:1 and 3.53:1 respectively across the corresponding Archive pairs checked. `DESIGN.md` reflects the adjusted tokens.
- The showcase uses a SvelteKit development flag at the load boundary. It serves synthetic data without reading or writing the laboratory database. Production navigation omits it and a direct page request returns 404.

## Rollout and boundaries

Rebuild the frontend image to deploy the change. PostgreSQL remains at Alembic revision `0003`. No API or database migration is required. Existing creation, scanner, receiving, transfer and movement endpoints remain in use.

Secondary workflows inherit the shared tokens and controls. Dense order-line and expenditure tables still use local horizontal scrolling where needed. Native datalist suggestions vary by browser. The storage selector and measurement components are demonstrated with synthetic data. Physical slot occupancy, instrumentation, public editorial routes and offline writes remain outside this milestone.
