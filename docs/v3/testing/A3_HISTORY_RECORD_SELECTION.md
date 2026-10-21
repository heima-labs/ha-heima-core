# A3 — durable history record selection, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.0–4.4 and Layer 1 §§3–4.
This block retrieves committed facts for declared state/event streams inside
one SQLite transaction. A state stream has its last record at or before the
request start plus every later transition in the interval. An event stream
has only occurrences within the declared endpoints. The selected rows retain
append order and complete decoded `HouseFact`s; this component makes no
retention or observation-completeness claim.

`prepare_history_query_index` builds an expression index over canonical
fact bytes during schema staging, including preexisting facts. The reader
checks the cycle marker and exact encoded fact, and rejects orphan or
conflicting rows. Its explicit value decoder comes from the staged generation.
The SQL uses fixed endpoint operators; no caller text enters the query.

| Technique | Evidence |
|---|---|
| Decision table | State versus event; present versus absent predecessor; included/excluded interval boundaries; marked versus orphan rows; valid versus conflicting cycle marker. |
| Boundary values | State at the exact start is predecessor, not a later transition; event exactly at the start follows the include-start bit; end exclusion removes a transition at the exact end. |
| MC/DC | Orphan, marker mismatch and stream identity independently fail; start and end endpoint bits are varied separately with otherwise valid rows. |
| Property | Seed 3145 generates 1–10 same-instant state transitions; the final append is always the predecessor and none repeats as a later transition. |
| Mutation | `mutation_history_record_selection.py`: 4/4 selected mutants killed (lost start predecessor, duplicated start transition, ignored orphan, ignored marker mismatch). |

Focused suite: 6 passed. SQLite may scan a one-row fixture; a forced-index
query-plan check verifies that the indexed expressions match the predicate.
The full historical result still requires durable retention/pruning metadata,
source availability and composition with the partial continuity readers.
Full V3: 2,929 passed (seed 3145); mypy 87 sources, Ruff lint/format and
diff check passed.
