# M4.4 verification

The PostgreSQL suite passed 64 tests after migrating through 0008. Alembic reported no schema drift. Batch coverage includes documented format rejection, conflicting active roll claims, concurrent claims, ordered execution, reloading execution records, finalisation retries, aborted batches, one-shot chemistry usage retries and transaction rollback. Existing recipe immutability, chemistry and film lifecycle tests also passed.

Ruff lint and formatting passed. Svelte reported zero errors and warnings. ESLint, Prettier, 16 frontend tests and the production build passed.

An isolated Compose project with synthetic records was exercised in headless Chromium. A phone-sized viewport created a batch through the frontend, confirmed planning, started execution, recorded a step start, reloaded the page and recovered the elapsed timer. The operator then recorded completion and finalised the batch. The film API reported developed only after finalisation.

Both themes rendered at 390 and 1440 CSS pixels without document overflow. Screenshots show the active process timeline and execution form. Browser fixtures were isolated from the existing local database. This verification does not constitute full accessibility testing or real-phone browser validation.

| Theme | Mobile execution | Desktop execution |
| --- | --- | --- |
| Archive | [Screenshot](archive-390-execution.png) | [Screenshot](archive-1440-execution.png) |
| Instrument | [Screenshot](instrument-390-execution.png) | [Screenshot](instrument-1440-execution.png) |

The local development stack upgraded to 0008 and reported database readiness. No production recipes or processing observations were added to its records.

Current limits include immutable plans, manual review of free-text compatibility, nonexclusive chemical plans, and visual reminders that require an open page. Known tank constraints require operator-supplied documentation. Uncertain and failed outcomes preserve the roll's earlier state for operator review. See ADR 0009 for transaction boundaries and migration considerations.
