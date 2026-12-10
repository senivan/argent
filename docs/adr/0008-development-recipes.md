# ADR 0008 — Development recipe versions

DevelopmentRecipe identifies a library entry. DevelopmentRecipeVersion stores a typed, ordered process document and a monotonic revision. Processing families and custom step names are extensible data. Fixed operation codes classify steps, including an operator-defined operation for combined steps.

Draft documents are editable. Publication freezes their content, identity, revision and creation time. Supersession and retirement retain the frozen document. PostgreSQL guards enforce immutability and forward lifecycle transitions. Copies create new draft revisions while preserving the source content. Revision allocation locks the recipe identity.

The JSONB document is validated by Pydantic before persistence. Film stock and formulation UUID references are checked by the application service. These embedded references currently lack database foreign keys. A future batch implementation must reference the version UUID and must preserve its immutable content.

Durations use exact decimal seconds. Temperatures and tolerances use Celsius, volumes use millilitres. Optional parameters remain null. Each step explicitly lists mandatory fields. Structured agitation parameters coexist with source instructions. Validation classification requires operator-supplied evidence and is never inferred.

Migration 0007 adds two tables and a PostgreSQL immutability trigger. Existing inventory and preparations are unaffected.

The current frontend provides structured core step inputs and a typed JSON editor for advanced parameters, evidence and source metadata. Comparison displays complete version documents side by side. Further structured controls and field-level differences remain follow-up work within recipe UI refinement.
