Argent — Design system
Status: baseline specification for M0.1 and subsequent milestones. Normative requirements use must; recommendations use should. The examples are illustrative, not production laboratory records.
1. Identity and direction
Argent is a photographic laboratory information management system, physical and digital archive, and eventually an experimental photographic publishing platform. Its visual language combines scientific instrumentation, archival restraint and independent photographic publishing.

The private application should feel approximately 80% scientific instrument and 20% photographic archive. The future public site reverses that emphasis. Both share a coherent identity, but not the same layout or information density.
- Information before decoration; typography and composition establish hierarchy.
- Tables before cards for operational records; images before interface chrome for photographic work.
- Colour communicates meaning, not arbitrary categorisation.
- Common physical operations should require minimal interaction.
- Precision must not imply certainty: unknown values, measurement limitations and stale readings are visible.
- Visual character emerges from typography, photography, composition and meaningful data.
Prohibited visual defaults: generic AI-generated SaaS styling, purple or blue-to-pink gradients, glassmorphism, neon glows, oversized pill-shaped cards, ornamental dashboards, fake film grain, decorative sprocket holes, excessive shadows, emoji as interface icons and gratuitous animation. No marketing hero sections inside the operational workspace. Actual photographs may contain any colours.
2. References
These are references for principles, not templates to reproduce or claims of affiliation.
Reference	Borrow	Do not copy
Linear	Compact navigation, information density, contextual actions and list/detail workflows	Branding, proprietary assets or product-specific layouts
Are.na	Quiet visual collections, relationships between objects, restrained image presentation	Its exact collection interface
IBM Carbon	Technical typography, accessible controls, tables, structured data visualisation	Wholesale enterprise dashboard styling
Magnum Photos	Image-led editorial composition, captions, photographic essays	Editorial assets or commercial identity
ILFORD PHOTO technical information	Characteristic curves, process documentation, technical notation	Manufacturer branding or unverified process specifications
IBM Plex	Coherent sans, mono and serif type families	Unrelated IBM brand elements
Lucide	Consistent functional iconography	Decorative icon overload
WCAG 2.2	Accessibility acceptance criteria	Treating automated checks as proof of full conformance


3. Colour and themes
Use semantic CSS custom properties. Components must consume semantic tokens rather than hardcoded colours. Theme names: Archive (light) and Instrument (dark). Follow system preference by default; persist explicit user selection. Both themes are first-class.
Token	Archive	Instrument
--canvas	#F4F3EF	#141615
--surface	#FAFAF7	#1B1E1C
--surface-raised	#FFFFFF	#252825
--border	#D6D7D1	#343833
--border-control	#787D76	#777E76
--text	#202220	#E4E5DF
--text-secondary	#60645F	#999F98
--accent	#647F70	#8BAD98
--action-bg	#486653	#8BAD98
--action-fg	#FFFFFF	#141615
--focus	#486653	#8BAD98
--success	#356347	#9BC3A5
--warning	#80591F	#E0B979
--danger	#A23F3B	#F0A29A
--info	#405F77	#A5BED4


The muted green accent is not automatically suitable as a text foreground or button background. Use the stronger action token for filled primary buttons. Derive separate subtle backgrounds, hover, pressed, selected and disabled tokens for each theme. Borders used to identify controls must have sufficient contrast; faint structural dividers need not serve that purpose.

Validate actual foreground/background pairs, including status treatments and interactive states, against WCAG 2.2 AA: 4.5:1 for ordinary text, 3:1 for large text and applicable non-text controls. Adjust token values if needed, documenting changes. Never use colour alone to convey a status. M0.1 darkened the Archive secondary-text and control-border tokens after measuring their contrast on interactive surfaces. See [ADR 0004](docs/adr/0004-argent-visual-foundation.md).
4. Typography
Use IBM Plex Sans for operational UI, IBM Plex Mono for identifiers and technical notation, IBM Plex Serif for future editorial work. Self-host appropriately licensed fonts where practical, retain licence notices, use WOFF2 and sensible fallback stacks. Avoid unnecessary font weights.
Role	Size / line height	Weight
Page heading	26 / 32 px	500–600
Section heading	18 / 24 px	500–600
Subheading	16 / 22 px	500
Body, forms, tables	14 / 20 px	400
Secondary metadata	12–13 / 18 px	400
Technical values	12–14 / 20 px	400–500
Instrument readings	28–48 px	400–500
Editorial heading	36–56 px, responsive	400–500
Editorial body	17–19 / 27–30 px	400


Use tabular numerals for quantities, clocks and numeric columns. Right-align comparable numeric table values. Keep units attached to measurements; show appropriate significant digits, not fictitious precision. Avoid extensive uppercase text; short identifiers and metadata labels may use it sparingly. Use rem-based type sizes to support browser zoom.

Wordmark: ARGENT in restrained Plex Sans, medium weight, subtle letter spacing. No standalone symbol or elaborate logo is required for M0.1.
5. Geometry and layout
- Base spacing: 4 px; scale: 4, 8, 12, 16, 24, 32, 48, 64 px.
- Default radius: 4 px; overlays: 6–8 px. Photographic images: square corners.
- Structural borders: 1 px. Shadows primarily for floating layers.
- Desktop sidebar: approximately 224 px, collapsible to approximately 56 px.
- Header: approximately 52 px. Content padding: 24–32 px desktop, 16 px mobile.
- Standard table rows: 44 px; optional compact rows: 36–40 px.
- Icons: Lucide, normally 16 or 20 px; use labelled controls or accessible names.
- Mobile touch targets: at least 44 × 44 CSS px for routine actions.
Responsive behaviour is content-driven. Suggested breakpoints: below 768 px mobile, 768–1023 px compact workspace, 1024 px and above desktop. Avoid fixed page widths. Operational tables may use local horizontal scrolling only when a faithful responsive list is impractical; the overall page must not overflow. Long identifiers and unbroken data must not break layouts.
6. Application shell and navigation
Desktop: persistent collapsible navigation, compact header, breadcrumbs, page-level actions, main content, optional contextual inspector. Use whitespace and section dividers rather than enclosing every group in cards.

Proposed information architecture (expose only implemented routes):
- Workspace: Overview, Activity.
- Materials: Catalogue, Procurement, Inventory.
- Photography: Film rolls, Cameras & equipment, Projects, Physical archive.
- Processing (later): Chemistry, Development, Digitisation, Environment.
- Settings: Laboratory configuration, Integrations (only when implemented).
Mobile: compact header and accessible navigation; prominent Scan entry point once implemented. Prefer a bottom navigation for frequent workflows when it fits, with remaining modules in a menu. Avoid duplicating navigation. Support browser back, direct URLs and safe-area insets.

The overview should show operationally useful information: incoming deliveries, exposed rolls awaiting development, loaded cameras, available stock and actionable exceptions. Use real data only. Avoid vanity metrics, gratuitous charts and fictitious activity feeds.
7. Shared components
Build accessible, composable Svelte components around semantic HTML. Keep shared UI independent of domain-specific API calls. Use a suitable accessible primitive library if justified; do not import an entire commercial dashboard template.

Required shared patterns:
- Application shell, navigation, breadcrumbs, page header and section header.
- Buttons (primary, secondary, quiet, destructive), icon buttons, links.
- Labelled inputs, selects, comboboxes, checkboxes, radio controls, date and numeric inputs.
- Search/filter toolbar, data table, pagination, responsive record list, bulk-action bar.
- Entity reference, status glyph/label, detail field, key-value group, timeline.
- Storage grid, slot selector, empty/unknown value display, measurement display.
- Dialog, drawer/action sheet, notification and inline validation.
- Loading, empty, error, permission-denied and offline/unavailable states.
Primary actions use the action colour; secondary actions are quiet or bordered. Destructive actions are explicit, never the default. Do not use badges for ordinary attributes such as manufacturer, format or ISO. A status should generally be a small glyph plus a label; semantic colour is optional and must have a purpose.
8. Operational list and detail pages
Lists
A standard page includes a title, optional record count, one principal creation action, search and contextual filters, results, and pagination when applicable. Support sorting, filtering, row selection and bulk operations where the domain requires them. Persist shareable search, filter and sort state in the URL. Use semantic tables for desktop operational records; mobile lists should retain the identity, status and primary action.

Row click may open a detail page, but must not interfere with nested links, selection or keyboard access. Provide explicit accessible links. Keep filters usable on narrow screens. Distinguish a genuinely empty collection from no search results and from a failed request.
Details
A record viewer, not a permanently editable form. Show readable identifier, name, current state, contextual actions, structured fields, linked entities and history. Use explicit edit forms and confirm successful persistence before updating success indicators. Tabs are justified when meaningful sections exist; avoid empty tabs for future features. Relationships must be navigable.
Domain-specific guidance for M1–M3
Area	Primary view	Key requirements
Catalogue	Searchable table	Distinguish film emulsion from retail package; barcode identifiers remain strings
Procurement	Orders table and order detail	Ordered, received, rejected and outstanding quantities; actual cost, currency and partial deliveries
Inventory	Stock table and location hierarchy	Distinguish available stock from physical items; show movement history
Film rolls	Table/list and roll detail	Stable readable ID, stock, format, EI where known, actual location, independent process/archive states
Cameras	Compact list or useful object cards	Currently loaded roll, format compatibility, quick load/unload actions
Exposed-film queue	Age-ordered list	Exposure dates where known, storage history, priority; no invented safe-storage expiry
Physical archive	Binder/sleeve index	Exact physical location and strip/frame ranges where known; independent of digitisation


Roll detail should become a signature interface: overview, lifecycle history and, as implemented, development records, scan sessions and numbered contact sheets. Show unknown information explicitly rather than defaulting to plausible values.
9. Mobile physical workflows
Mobile is a laboratory terminal, not merely a compressed desktop dashboard.

Optimise for receiving film, scanning a manufacturer barcode, loading a camera, finishing a roll, placing it into storage and locating negatives. Scanning must be reachable in one interaction from the mobile workspace once implemented. Provide manual identifier entry and camera-permission error recovery. Manufacturer barcode identifies a product, never a specific roll.

Use short steps, searchable selectors, a clear review/confirmation stage where appropriate, and explicit feedback. Show the exact roll and destination before committing a physical transfer. Preserve entered values on recoverable errors. Do not show successful completion before server confirmation. Offline queuing is not assumed; if not implemented, explain connectivity failures and permit safe retries.
10. Physical storage visualisation
Render actual numbered trays, slots, reusable exposed-film pods and binder/sleeve positions from stored configuration. Do not hardcode a universal tray geometry. Display the physical identifier, occupancy state and associated roll. Provide selectable slots with a keyboard-accessible list alternative and clear available, occupied and unavailable states.

Represent unexposed inventory and exposed-film preservation separately. Protection attributes must distinguish verified from unverified properties. No speculative claims of airtightness, light-tightness or latent-image lifetime.
11. Instrumentation and scientific data (future)
Instrument screens prioritise active stage, remaining time, actual temperature, target temperature, next scheduled action and visible faults. Clearly distinguish live, stale and historical readings. Dark theme is not a certified photographic safelight; never imply that a phone or display is safe around unprotected photosensitive material.

Scientific charts must include labelled axes, physical units, reference values where relevant, accessible series distinctions and uncertainty when available. Missing samples remain missing; do not silently interpolate or smooth away deviations. Separate measured, calculated and target values. Do not fabricate telemetry. Alarm state and data freshness must remain visible even if charts are unavailable.
12. Photographic and editorial presentation (future)
Immich is the sole permanent photographic media archive. Use authorised preview retrieval through the application adapter. Preserve native photographic aspect ratios in viewing modes; any contact-sheet crop must be explicit and must not alter originals. Neutral viewing backgrounds, square image corners, stable frame numbers. Technical provenance remains accessible without obstructing images.

Public gallery and journal use spacious editorial composition, Plex Serif titles/body, restrained captions, image-led essays and visible selected provenance. Public navigation may include Works, Journal, Processes and About once implemented. No internal operational navigation, private identifiers or unpublished media exposed by default. Explicit publication records govern public access.
13. Interaction, accessibility and validation
- Target WCAG 2.2 AA; use semantic headings, labels, tables and landmarks.
- Visible keyboard focus, logical tab order, accessible icon names, dialog focus management and screen-reader status announcements.
- No colour-only state distinctions. Respect reduced-motion and zoom preferences.
- Transitions around 100–180 ms where useful; no mandatory decorative motion.
- Distinguish pending, confirmed success and failure. Prevent double submission where relevant; backend idempotency remains mandatory.
- Confirm destructive and irreversible operations; preserve form data on recoverable failure.
- Test both themes, keyboard use, narrow screens, long text and empty/error/loading states.
- Representative viewport checks: 390, 768 and 1440 CSS px; also verify reflow at 320 CSS px and browser zoom.
14. M0.1 delivery and maintenance
M0.1 establishes semantic tokens, typography, responsive shell, accessible shared primitives and a development-only component showcase. Include synthetic fixtures for lists, detail pages, statuses, storage, forms and measurements. Never insert fixtures into the real laboratory database. Keep showcase routes out of production builds or otherwise inaccessible in production.

Subsequent milestones reuse these primitives and extend the system only when needed. Significant deviations require an explicit design decision recorded in docs/adr/ and an update to this file where appropriate.

Definition of done: relevant frontend checks pass; both themes and responsive layouts are inspected; contrast and keyboard checks are documented; representative screenshots are captured when browser tooling is available. Report what was actually verified and any outstanding limitations. A successful build alone is not visual validation.
