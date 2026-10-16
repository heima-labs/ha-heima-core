# Incremental fact overflow — 2026-10-16

## Decision, contract and scope

The developer approved incremental reference indexes, accepting extra metadata
memory to avoid rebuilding the full queue at each pressure admission. Planning
`907fdf2`, Layer 0 §4.6 owns all eviction/loss rules; §4.2/4.4 own ordering and
acknowledgement. No policy, numerical latency gate, queue budget, payload format,
SQLite schema, HA contract or dependency change is introduced.

The previous three structural regressions failed on e1c6de4 as expected: full
snapshot forbidden; marker serializations 28 for 10 pending records and 2,008 for
1,000 pending records, even though only two events were dropped. They pass after
the fix. Source edits were made and verified in a temporary mirror because this
session's writable root excludes the implementation sibling; only focused reviewed
changes are applied back. Existing review/handoff edits belong to this same work.

## Implementation

- FactEvictionIndex keeps latest-state references, an ordered event set and an
  indexed minimum heap for superseded states. Removing acknowledged/discarded
  records eagerly removes heap positions; no tombstone backlog or payload copy.
  Superseded ordering uses original AppendOrder, not the later time of demotion.
- BoundedPendingFacts uses OrderedDict so oldest-prefix traversal does not repeatedly
  walk deleted hash-table slots. Internal delta application validates affected refs,
  accounting, capacity and incoming retention before mutation; only affected records
  are removed. It consumes discarded input's high-water and rotates snapshot identity.
  The existing public snapshot/fence/lease interfaces and legacy application remain.
- The live pressure path consumes lazy index prefixes, without a complete snapshot,
  full candidate partition or survivor rebuild. Event-only pressure normally touches
  only incoming plus discarded items. State priority may use O(log n) heap operations.
- Shared plan_indexed_overflow owns policy for both the indexed owner and the existing
  pure snapshot wrapper. The wrapper remains O(n) and validates its full external
  snapshot; it is no longer used by live pressure admission.
- Trusted staged fact entries reuse prepared metadata and the installed binding's
  validated reference; hypothetical stream losses are not serialized. Local ranges
  accumulate for changed streams, with final immutable marker versions built once.
  Fixed-width canonical instants make existing marker sizes invariant under extension.
  Global replacement folds existing/changed ranges; global changes serialize once.
- Pending payloads remain owned once. Active worker leases may still pin discarded
  records, counted separately as before. Ack/retry never resurrects lost records or
  clears a newer marker version. Index removal checks surviving queue membership.

The new indexes use O(n) reference metadata and update work. Ordinary append is O(1)
for events, O(log n) when a state demotes another. Pressure depends on the selected
prefix, plus changed loss streams; it is not a constant-time guarantee. Global
replacement may fold the staged loss-marker inventory, and large eviction/ack sets
still cost proportional work. No additional worker or payload journal was added.

## Decision tables and boundaries

Existing queue/overflow suites and the new incremental tests exercise:

| Conditions | Required result / evidence |
| --- | --- |
| Fits, event/state | retain, correct index membership; no loss projection/scan |
| Pressure, superseded states exist | oldest superseded first, latest preserved |
| Demotion order differs from append order | eviction follows AppendOrder |
| Superseded exhausted, events exist | oldest event across streams, no deduplication |
| Incoming event exactly equals available budget | it remains eligible for ordinary event eviction; protected old state survives |
| Oversized incoming | discard immediately; state/global vs event/stream distinction |
| Marker growth prevents fitting | global replacement preserves earliest loss |
| Protected records alone exceed budget | oldest protected loss and invalidation |
| Existing global + ordinary loss | extend history without advancing invalidation |
| Existing global + protected loss | advance invalidation, keep earliest history |
| Active lease + overflow + ack/retry | no resurrection; exact survivor index refs |
| Repeated complete drain | no residual event/latest/heap references |
| Invalid/duplicate/unknown delta refs or bytes | reject before any mutation |

BVA: previous budget -1/at/+1, exactly-full incoming event, zero/negative reserve,
empty heap, one item, left child only, both children, root/interior/last deletion,
negative/zero/positive cycle ids, empty retention, repeated delta revision (including
zero reserve), legacy exact-capacity application, and large unrelated populations.
Sizes 10/1,000 validate pressure work does not grow with unaffected records; a bulk
loss of over 990 events in one stream performs at most three stream projections.

## MC/DC

The refactor uses nested single conditions for index include/kind, heap child choice,
retention validation and marker/global decisions. For `original or updates` at the
marker-collapse decision, existing named cases give:

- neither: protected-latest/boundary overflow (`test_protected_latest_and_boundaries_drop_in_oldest_order_and_use_earlier_loss_start`);
- original only: `test_global_replacement_preserves_old_stream_loss_start_and_keeps_remaining_boundaries`;
- updates only: `test_marker_growth_can_require_global_without_dropping_a_latest_state`.

These independently change each atomic condition against the false/false baseline.
Other compound predicates are unchanged and keep their previous evidence. New
non-None conjunction assertions express internal paired invariants: both bounds,
and both invalidation fields, are always set together. Mixed truth values cannot
be reached through admitted inputs; no independent-condition coverage is claimed
for those infeasible pairs. Passing branch coverage alone is not MC/DC evidence.

## Properties and differential evidence

Hypothesis, seed3145: generated admissions, source kinds/keys, payload sizes, budget
changes and writer ack/retry assert index membership/order equals the retained
records, exact byte bounds, no stale heap positions and no residual references.
Generated arbitrary heap insert/delete orders assert sorted bounded enumeration
and exact membership after every deletion. Existing properties cover full loss
partitioning, markers and lease lifetime/accounting. Final new file has 26 tests.

Additional one-step differential experiment: 10,000 generated admissions against
the actual pre-fix planner loaded from e1c6de4, seed41046. All discarded/retained
orders, stream/global losses and accounted bytes matched, with intervening capacity
changes and worker settlements. It supplements specified invariants, not an oracle
copied from the changed algorithm. No reference source was added to the runtime.

## Measurements and unresolved latency scope

On this native arm64 host, Python3.14.5, full 32 MiB queue, 79,144 tiny valid events:
30 new admissions, median **0.0313 ms**, max **0.1352 ms**, min **0.0288 ms**.
The pre-fix review measured ~2,871.87 ms. Incoming fact construction is excluded.
The later removal of an unreachable lazy suffix does not change measured work.

Mass loss remains visible:

- Synthetic 32 MiB -> reserve-only budget: 79,145 discards, **237.24 ms**.
  Reserve-only is a stress fixture, below the production 32 MiB minimum.
- Production-sized 64 MiB -> 32 MiB budget reduction: 158,145 initial events,
  79,166 discards, **307.32 ms**; 78,980 remain and accounted bytes = 33,554,027.
  This run overlapped final checks; treat timings as indicative, not a certified bound.

The repeated queue-wide saturation defect is corrected. After reviewing the mass
removal measurement, the developer explicitly accepted it as a known limitation
and deferred further optimization (2026-10-16). It does not block subsequent
implementation/integration. Keep the current code and measure duration/frequency
in future HA and slower-hardware tests, including possible budget oscillation.
Revisit only on concrete operational delays. No numerical time budget, changed
drop rule, Raspberry Pi bound or full §4.6 responsiveness certification follows.
This decision supersedes the earlier mass-eviction gate in the implementation handoff.

Reproduce local steady pressure and synthetic mass loss with:
`.venv-v3/bin/python -m tests.v3.benchmark_incremental_overflow`.

## Verification

- New focused file: 26 passed, seed3145.
- Full V3 suite: **2,156 passed**, 13.34 s in temporary mirror, then **2,156 passed
  in 15.53 s** in the actual implementation worktree, seed3145; Hypothesis example
  storage redirected to /private/tmp, no fallback warnings. Ruff/format/mypy also
  repeated successfully in the actual implementation worktree.
- Ruff lint: passed; Ruff format: 127 files formatted; mypy: 48 sources passed.
- Mutation: 1,276 total / 979 killed / 297 reviewed equivalents; no timeout/error.
  Supplements: 13 overflow + 15 queue + 4 incremental seeds killed, clean baselines.
  See INCREMENTAL_OVERFLOW_MUTANTS.md for exact IDs and review.
- Initial fixture/format/type issues were corrected before final verification;
  mutation findings strengthened boundary/revision tests and removed dead iteration.
- No live HA/Pi test, SQLite host integration, planning edits, push or deployment.
