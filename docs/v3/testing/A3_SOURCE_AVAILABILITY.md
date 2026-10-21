# A3 — required-source availability assessment, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.4 with Layer 1 fact/provenance
dependencies. `assess_source_availability` consumes selected committed state
records and separately supplied, stream-scoped source-age gaps. An unavailable
predecessor remains unavailable until the first later available transition;
an unavailable state transition begins at its own fact instant and ends just
before the next available transition. A missing predecessor or untrusted
source-gap metadata reports `continuity_metadata_unknown`. Event streams do
not acquire an invented state-availability interval.

This is a pure partial assessment. The caller must select only required
streams, prove durable source-age boundaries, and combine this result with
process, clock, queue and retention evidence. No durable source-gap writer or
reader exists yet.

| Technique | Evidence |
|---|---|
| Decision table | Available/unavailable predecessor; transition to unavailable/available; event stream; known source-age gap; missing predecessor; untrusted metadata. |
| Boundary values | Unavailability at included end affects that instant; excluded end does not. Unavailable and recovered transitions at the same instant leave no positive-duration gap. |
| MC/DC | Missing predecessor and untrusted metadata each independently cause unknown; a known gap affects an otherwise available stream. |
| Property | Hypothesis seed 3145 varies first unavailable transition within a bounded interval and 1–5 same-instant append records; first incomplete instant remains that transition. |
| Mutation | `mutation_source_availability.py`: 4/4 selected mutants killed (ignored unavailable predecessor, missing predecessor, source-age gap, or unavailable transition). |

Focused suite: 7 passed.
Full V3: 2,936 passed (seed 3145); mypy 88 sources, Ruff lint/format and
diff check passed.
