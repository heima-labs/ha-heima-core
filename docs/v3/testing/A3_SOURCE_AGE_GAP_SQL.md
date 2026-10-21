# A3 — durable source-age gap boundaries, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.4 and Layer 2 §3.2.
`sqlite_source_age_gaps.py` records the known expiry and first valid recovery
barrier for a required state stream as separate idempotent boundary rows. The
writer requires the stream's durable kind binding; an exact replay succeeds
and a changed boundary under the same `(stream_ref, gap_id, boundary)` fails.
The caller composes these writes with its ordinary end-of-cycle transaction
and publishes a receipt only after COMMIT.

`ReadSourceAgeGaps` selects only required state streams and checks their
durable identity. A missing closing row leaves the gap open through the
request end. An orphan/reversed boundary, missing/mismatched binding or
pending acknowledgement makes metadata untrustworthy. The closing barrier
is excluded, since the first valid observation restores availability.
This reader supplies gap evidence to `assess_source_availability`; it does
not certify the full historical result or prune old gap rows.

| Technique | Evidence |
|---|---|
| Decision table | Open/closed, requested/unrelated, state/event, matching/missing binding, exact/conflicting replay, pending/acknowledged. |
| Boundary values | Opening included; first valid recovery barrier excluded; open gap continues through the requested end. |
| MC/DC | Orphan, reversed, pending and missing-binding conditions independently make proof untrustworthy. |
| Property | Hypothesis seed 3145 varies opening and positive duration; every recovered gap retains an excluded end. |
| Mutation | `mutation_sqlite_source_age_gaps.py`: 3/3 selected mutants killed (conflicting replay, orphan close, recovery endpoint). |

Focused suite: 6 passed.
Full V3: 2,942 passed (seed 3145); mypy 89 sources, Ruff lint/format and
diff check passed.
