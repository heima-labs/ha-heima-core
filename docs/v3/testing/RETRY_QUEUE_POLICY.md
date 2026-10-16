# Retry queue budget, byte accounting and eviction priority — impact before code

Parent `2e51cee`, committed and pushed at developer request; HEAD and tracking
branch match. Planning `aa4455a` read-only with Claude's CA4-106 L6/L8/navigation
edits; L0 §4.0/§4.1/§4.2/§4.4/§4.6/§9/§10/§13 own this slice.

Implement pure mechanisms used by the future bounded queue, not an interim
unbounded queue. No writer, enqueue API, acknowledgement or gap recovery claimed.
Reuse AppendOrder, FactIdentityKey, canonical_json_bytes and immutable HouseFact.
No dependencies, HA contract or persisted SQL schema change.

- Budget from explicit positive enforceable memory-limit bytes or None (absent/
  unenforceable already resolved by future health adapter). Unknown uses 32 MiB;
  otherwise max(32 MiB, 5% limit). Integer byte capacity is the floor of the exact
  rational limit/20: an indivisible byte fits iff it does not exceed the formula.
  Diagnostics source is floor until the exact 5% strictly exceeds it. Recompute
  will be called only on snapshot publication by its future owner, not per append.
- Canonical full-fact/order envelope bytes provide exact UTF-8 payload accounting,
  including append metadata. Bytes are immutable and can be prepared once before
  queue admission; retry need not reserialize. This is an internal queue accounting
  representation, not source authority, a new fact field, or the SQL schema.
- Pure overflow priority partition over immutable index candidates: superseded
  state appends first in append order, then events in append order; remaining
  latest states and continuity boundaries in append order are a distinct global-
  only tier. State identity is WHAT+WHERE. No value equality/event deduplication.
  Require unique increasing coordinator positions. Resolve no patterns/HA/disk.
  Run O(n) selection only upon overflow, not ordinary admission. Return order refs,
  not another retained fact payload journal.

The selector cannot choose how many bytes to evict until the queue owner accounts
for stream loss-marker growth/reserved global-marker space. It does not license
ordinary eviction of protected items. Future queue owner must atomically record
losses, distinguish first-loss history start from invalidation append boundary,
keep current index/buffer untouched, preserve in-flight retry semantics, and only
recover keys after matching durable acknowledgement. No arbitrary marker schema,
fixed marker reserve, closure or per-key baseline rule is chosen in this slice.

Expected files: retry_queue_policy.py, focused tests and semantic mutation runner,
config/README/working-resume context and evidence. Five methods: explicit budget
and state/event/boundary priority tables; integer-byte threshold ±1 and order/
stream boundaries; MC/DC for compounds; generated partitions preserving order,
latest-per-key protection, event multiplicity and canonical byte accounting;
fresh mutmut of new module plus module constants/record decorators semantic seeds.

## Verification

44 focused tests and 1775 full V3 tests pass (seed 3145); Ruff lint/format 97 files,
mypy 37 source files. Native arm64 Python 3.14.5; no throughput, HA, writer/crash or
actual overflow-epoch recovery claim. The runtime index/buffer are unchanged.

| Budget input | Whole-byte capacity | Diagnostic source |
| --- | --- | --- |
| None | 33554432 | floor |
| Positive limit below / equal to 671088640 | 33554432 | floor |
| Limit 671088641..671088659 | 33554432 | memory_limit |
| Limit 671088660 | 33554433 | memory_limit |
| Limit 1 GiB | 53687091 | memory_limit |
| Limit 8 GiB | 429496729 | memory_limit |
| Nonpositive integer / other type including bool | Reject / reject | No guessed value |

A fractional 5% above the floor can identify memory_limit as the source while
still having the same usable whole-byte capacity as the floor. This is exact
arithmetic, not a tolerance. Probe invalid/non-enforceable capability normalization
remains the health adapter's job; this function accepts only a normalized limit.

| Pending item | Priority tier |
| --- | --- |
| State with a later state for the same WHAT+WHERE | First, FIFO |
| Event (even repeated equal payload) | Second, FIFO |
| Latest state of a key | Protected, global overflow only |
| Continuity / gap boundary | Protected, global overflow only |

Unknown kinds, state without a state key, non-state with a state key, mutable
candidate sequence, non-candidates and duplicate/regressing append positions are
rejected. Type/room boundaries, empty queue, singleton and multiple-key interleaved
queues are covered. Input and returned order references remain immutable; selection
neither stores another payload copy nor changes live current/history.

BVA: memory threshold ±1 byte, last fractional byte before capacity grows, next
whole byte, zero/negative/type boundaries; same/different key and repeated/later/
regressing cycle/ordinal boundaries. Three seeded properties use an independent
Fraction oracle for exact byte capacity, per-candidate later-same-key lookup for
priority/latest protection, and full Unicode canonical round trips. They assert
partition exhaustiveness/disjointness, FIFO and event multiplicity. Functional
properties disable timing deadlines locally. MC/DC N/A: only sequential single-
condition production guards, no compound Boolean decision.

Mutation: fresh 141 generated, 93 killed, 48 reviewed equivalent generic exception-
prose changes; zero errors/timeouts/skips/untested/interrupted. Fourteen semantic
seeds killed on clean 44-test baseline, including record frozen/slots, module
constants, priority direction/order, lost latest-key tracking, boundary protection,
repeated event loss and incomplete fact accounting. Full exact diffs/proofs in
[RETRY_QUEUE_POLICY_MUTANTS.md](RETRY_QUEUE_POLICY_MUTANTS.md). Permanent scope now
31 modules. No production defect or specification contradiction found in this slice.

## Integration obligations

No operational queue is instantiated. These pure calculations do not enforce an
installed generation, health snapshot publication timing, capacity admission, loss
markers, global invalidation, writer-in-flight ownership, durable receipts or
recovery closure. The selector's linear scan is not a throughput claim or a
required choice for the HA admission path; the concrete queue can maintain tier
indexes incrementally while preserving these exact priorities. In particular,
byte accounting must include all pending continuity/loss metadata and reserved
space for the fixed global marker. A decrease in published budget never removes
items by itself: apply it at the next overflow check. Neither a calculated plan
nor returned encoded bytes acknowledge any boundary or re-seed a key.
