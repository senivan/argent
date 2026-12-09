# ADR 0007 — Formulations and working solutions

Status: Accepted in M4.2

## Published records and calculation

A formulation identity groups published revisions. A revision pins the output chemistry SKU, reference batch size, ordered ingredient steps, sources and documented constraints. PostgreSQL permits an initial publication transaction to insert ingredients and seal the revision. A sealed revision and its ingredients are immutable. Publishing a new revision preserves all existing preparation references.

Concentrate-to-water and concentrate-to-final-volume ratios have separate methods and validation. Fixed ingredients scale against the reference batch using decimal quantities at six-place inventory precision. A final-volume top-up step scales the target and leaves the planned ingredient quantity unspecified. The operator records the actual amount withdrawn and the measured or reported yield independently. Stock units must match the recorded ingredient and output units. Ratio validation can compare litres with millilitres without assuming density or additive liquid volumes.

## Physical stock and provenance

A preparation produces one distinct inventory lot in one identified chemical container. One transaction locks the relevant stock and container records, debits input lots through the existing movement service, credits the prepared lot and writes provenance. Input withdrawals retain their own movement identifiers, and the preparation ties them together with a shared operation identifier. Request keys make publication, preparation and solution operations safe to retry.

Inventory movements remain authoritative for quantity and location. The chemistry bottle has at most one active lot, and the prepared lot retains its identity when transferred. A transfer between bottles at the same location appears in solution history without changing the stock balance. Withdrawal, one-shot use, replenishment and disposal record the amount that physically moved. Replenishment links a separate prepared replenisher and records the observed resulting amount. Empty bottles become available for another lot. Recorded holds affect availability while preserving physical quantities for inspection or disposal.

One preparation can draw an ingredient from multiple lots through the API. The browser form selects one lot per step. The original preparation and its constituent movements are immutable. Grouped solution operations cannot be reversed by reversing an individual inventory movement. Opening and condition updates append observations. A dedicated workflow to reverse an entire preparation is outside this milestone.

## Processing capacity

A known limit carries a manufacturer or operator basis, a definition, a unit and a source. It applies to the recorded batch. Usage events aggregate explicitly reported quantities in that unit. An omitted usage estimate, withdrawal, partial disposal or replenishment can make remaining capacity unknown. Volume and capacity stay separate, and a transfer preserves the estimate. Expiration guidance and its source are recorded separately from an optional expiration date. These records convey supplied guidance and operator observations.

## Migration

Revision `0006` adds formulation, preparation and solution history tables and their append-only PostgreSQL guards. Existing products, chemistry lots and stock balances carry forward. Once preparations exist, the downgrade is blocked to preserve stock provenance. Back up the database before upgrades on deployments with production records.
