# A4 critical-entity checkpoint storage — 2026-10-22

Planning `23d3e9d`, Layer 0 §§4.1/7.3/8 and Layer 1 §3. The A4 storage
primitive accepts only caller-selected, normalized, redacted projections
for an explicit critical-entity allowlist. Each projection is detached via
`PersistedProjection` validation, then wrapped in a canonical typed envelope
bounded to 8 KiB. Invalid or absent entries are omitted from the next atomic
replacement, so a stale baseline cannot survive them. The reader validates
the entire committed snapshot, including duplicate JSON keys, identity and
canonical encoding; corruption grants no partial baseline. Replacement is
strictly ordered by its checkpoint instant, and exact replay is a no-op.

Decision table: allowed valid entry → persist; allowed missing/invalid entry
→ omit and erase its old baseline; unlisted entry → reject; duplicate or
empty allowlist id → reject; equal instant/same bytes → no-op; equal
instant/different bytes or earlier instant → reject; later instant → replace.
Boundary tests cover empty/missing entries, an envelope above 8 KiB,
transaction presence, same and adjacent checkpoint instants. The allowlist
validation's independent conditions have examples for duplicate IDs,
empty ID and unlisted projection; the replay decision has equal/same,
equal/different and earlier cases. Seeded Hypothesis cases mutate an input
mapping after preparation and prove committed bytes cannot alias it. Three
targeted mutants were killed: skip stale-baseline deletion, remove envelope
bound and accept wrong stored identity.

Focused checkpoint/startup tests: 41 passed. Full V3 suite: 3,115 passed
with `PYTHONHASHSEED=3145`; mypy 111 sources, Ruff lint/format and diff
check passed. This slice supplies only the critical
entity partition and its startup schema. The dirty owner, 60-second cadence,
target snapshots, classification and confirmation lifecycle still need their
own blocks and their Layer-2/5/6 producers.
