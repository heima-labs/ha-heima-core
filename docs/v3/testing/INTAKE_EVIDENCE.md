# Complete intake evidence boundary — 2026-10-16

Planning Layer 0 §§4.4 and 4.6 require a new HA intake with valid source
health and an explicit current-cycle availability result for every staged read
binding. A single entity edge, timer, cached value or `CycleInputBarrier` alone
cannot close a global gap. `HAIntakeCollector` is a one-shot core check around
one adapter-supplied read: it binds a staged generation/cycle, accepts one
boolean result per declared binding, and issues `CompleteIntakeEvidence` only
after exact membership, cycle and source-health validation. `available=False`
counts as an explicit result. It stores no raw HA state and clears the transient
availability map on seal. A SHA-256 fingerprint of canonical generation,
barrier and sorted results gives later closure storage a bounded intake identity.

The current V3 checkout has no Layer 2 read-binding registry or HA intake
adapter. The future adapter must supply the active staged binding inventory,
perform a fresh HA read, pass its valid source-health result and record each
current-cycle result. These values are trusted inputs; this pure collector
cannot independently prove their origin or assert that the active generation
remained installed. The evidence is therefore an internal prerequisite, not
authorization to close a durable gap by itself.

## Five-method evidence

- Decision table: valid health plus exact results issues evidence; missing
  result or invalid health rejects; `available=False` succeeds; duplicate,
  unknown, foreign-cycle and nonboolean results reject without consuming a
  valid binding. A failed seal consumes the collector, requiring a new intake.
- Boundary values: zero staged bindings still needs valid health; one missing
  from two fails; empty/duplicate/noncanonical binding identifiers reject;
  generation-id projection at the 8 KiB limit succeeds and one byte over fails.
- MC/DC: no compound Python Boolean decision was added. The independent
  membership, cycle, health and availability conditions are varied separately
  in the decision table; the existing source-health semantics are not inferred
  from individual availability booleans.
- Property based: 40 Hypothesis examples (seed 3145) generate unique binding
  maps and boolean results; different registration/result orders produce the
  same fingerprint and exact count. Changing availability or barrier ordinal
  changes the fingerprint in a separate discriminating test.
- Mutation: pinned mutmut 3.8.0 in an isolated copy, only
  `runtime/intake_evidence.py`, selected test file, seed 3145, four children.
  166 generated; 96 initially killed. Surviving non-equivalent Unicode
  validation and generation-size boundary mutants led to two tests; final
  **98 killed, 68 reviewed equivalents**, zero timeout/error/no-test. Of the
  equivalents, 66 change only exception text, one changes a same-length
  validation-only projection key, and one changes a private initial false
  sentinel to `None` while it is used only by truthiness.

No live HA or hardware intake was exercised. Full suite, lint, format and type
results are recorded in `WORKING_CONTEXT.md`.
