# A3 — durable clock-gap coverage, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§3.5/4.4 and Layer 1 instant
dependency. A detected discontinuity is process-wide. Its separate opening
and closing boundaries are durable metadata; an unacknowledged boundary or
unknown metadata cannot certify observation continuity.

`ReadClockGapCoverage` reads all persisted boundary rows in one SQLite
transaction and correlates them by gap id. A missing closing row remains an
open gap through the request. An orphan closing row, malformed instant or
reversed extent makes metadata unknown. The caller supplies truthful matched
pending-boundary acknowledgement; the result is a partial coverage source,
to be combined with process and required-stream coverage. It does not infer
the clock detector's direction or floor-recovery rule from SQL rows.

| Technique | Evidence |
|---|---|
| Decision table | No gap / open / closed, acknowledged / pending, valid / orphan / reversed / malformed, independent gap ids. |
| Boundary values | Request before and at opening; excluded request end exactly at opening; included opening; excluded closing; point immediately after closure; empty/one/multiple durable ids. |
| MC/DC | Pending flag alone changes metadata trust. A closing row alone changes the result after its end. Opening presence alone changes orphan acceptance. End order and endpoint inclusion are varied separately by tests. |
| Property | Hypothesis seed 3145 generates closed gap ends and pre-opening points; pre-opening and excluded closing point stay complete while the opening point stays incomplete. |
| Mutation | `mutation_read_clock_gap_coverage.py` killed 4/4 selected mutants: trust pending, omit open extent, include closed end, trust orphan closing. |

Focused suite: 7 passed. Full V3: 2,908 passed (seed 3145); mypy 84 sources,
Ruff lint/format and diff check passed. No live HA or hardware test ran. Durable metadata
pruning and the complete historical reader remain separate A3 blocks.
