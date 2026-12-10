# ADR 0009 — Manual development batch execution

Status: Accepted for M4.4

## Intent and execution

A batch references a published immutable recipe version. Its identity, original plan and recipe reference are frozen in PostgreSQL. Film membership uses foreign keys and an active partial unique index so a physical roll has at most one active batch, including drafts. Tank assignment is checked under an equipment row lock for planned and running batches. Operators abort unwanted drafts to release their rolls.

The plan contains film and equipment selections, step-to-solution assignments, expected processing usage, optional documented tank constraints and the operator identity. Documented tank formats and roll capacity are enforced when supplied. Equipment status, recipe stock applicability, required formulation, processing role, physical volume and known processing capacity are checked. Unknown process compatibility, tank documentation and chemical capacity require operator review. Source-free tank constraints are rejected.

Solution assignments are plans. They do not debit stock or provide exclusive chemical reservations. Shared assignments generate an advisory warning and availability is checked again at use. Known planned capacity usage is aggregated per solution. Final physical identity must be confirmed by the operator.

## Transactions and actual history

Batch events are append-only observations, with retry keys, payload digests and aware timestamps. Step starts and completions progress in recipe order. A manual step start records the operator-confirmed solution use through the existing Solutions service in the same transaction. One-shot use consumes the entire remaining physical solution, as explicitly labelled in the interface. Reuse records processing usage without an inferred volume loss. Source movements and usage events retain the batch and step reference in notes.

The Solutions service accepts caller-owned transactions. Its existing callers retain the default commit behaviour. Roll finalisation uses a Film service method that appends the existing lifecycle event and closes the current storage interval without inventing an external laboratory record. Completing a batch with a confirmed developed outcome updates all rolls in the batch transaction. A failed roll update rolls back finalisation. An uncertain or failed outcome retains the previous roll condition and the recorded batch history. Abort and failure preserve any chemistry already used.

Elapsed timers derive from persisted step-start timestamps, with optional explicitly recorded observation times. Timers and visual agitation interval reminders run in the browser. Only operator commands change step or batch state. An expired timer creates no completion event.

## Migration and current limits

Migration 0008 adds batches, membership and append-only events. Existing inventory, external development and recipe history carry forward. Back up a populated database before upgrading. Downgrading removes batch history and should be avoided after real processing records exist.

Planning is immutable after creation. Correct an unstarted plan by aborting it and creating a replacement. Equipment documentation is attached to the batch plan rather than inferred from the equipment model. Custom free-text compatibility criteria require manual review. Planning is not an exclusive reservation of chemistry. Event times must be chronological and between batch creation and recording.

Visual reminders require an open browser page. Background alerts, offline execution, historical batch imports and hardware control are outside this implementation. Authentication remains the deployment prerequisite documented by earlier milestones.
