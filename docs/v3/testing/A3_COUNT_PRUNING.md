# A3 — per-type count ceiling, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.3. Background
`EnforceCountCeilings` applies the hard default of 50,000 records per
`fact_type` after ordinary time pruning; callers may stage a stricter limit,
never a higher one. It validates committed fact/marker/binding identity
through shared `retained_fact_inventory.py`, protects the latest state for
each `FactIdentityKey`, and removes oldest eligible records by fact instant
and append order. Every affected stream receives its latest evicted fact
instant in `stream_early_pruning_v1` in the same SQLite transaction.
If protected latest records alone exceed the limit, it reports that pressure
without deleting current state. Global byte watermark maintenance remains.

| Technique | Evidence |
|---|---|
| Decision table | Superseded/latest state, event, affected/unaffected stream, below/above ceiling, protected cardinality over ceiling. |
| Boundary values | Exactly at limit deletes zero; one over limit deletes the oldest eligible; limit 50,001 is rejected. |
| MC/DC | Age order, latest-state protection and per-type count independently affect victim choice; a stream marker appears only when that stream loses a row. |
| Property | Hypothesis seed 3145 varies 1–6 event facts at a strict test limit of two; only the two newest survive. |
| Mutation | `mutation_count_pruning.py`: 4/4 selected mutants killed (newest victim, omitted marker, oldest state treated as latest, limit above 50,000). `mutation_time_pruning.py` still kills 4/4 after extraction of the shared inventory. |

Focused count/time suites: 11 passed.
Full V3: 2,964 passed (seed 3145); mypy 95 sources, Ruff lint/format and
diff check passed.
