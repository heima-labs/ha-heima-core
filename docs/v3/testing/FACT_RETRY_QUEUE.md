# Fact retry queue — impact before code

Owns L0 §4.2/4.4/4.6 and dependency closure L0-STATE-HISTORY/OBSERVATION-COVERAGE.
Planning aa4455a read-only; dirty CA4-106..109 now includes L0 §10.1 health
occurrences, not changed queue rules. No planning edits. Reuse BoundedPendingFacts,
PreparedPendingFact, stable staged bindings, snapshots and complete pure planner.

Build FactRetryQueue: one fact payload dictionary inside the existing primitive,
one finite staged binding index, pending stream markers or current global epoch,
fixed global reserve plus exact stream bytes. O(1) normal append, O(n) pressure
snapshot/plan/application; no I/O/await/HA objects. No external prepare/apply gap:
owner computes and applies in one serialized call. Primitive retention operation
is internal and accepts a current snapshot, validated retained subsequence and
actual reserve, not a public authority to omit declared loss. High-water consumes
accepted input even if overflow discards it.

Worker lifetime: one immutable lease shares existing prepared objects; overflow
removes logical queued references, while the one active lease can hold discarded
objects until its worker settles. Track detached in-flight canonical bytes
separately; never call them released physical memory. This is not a second payload
journal or another retry queue. Queue budget is the §4.6 canonical logical queued
bytes; resident shared objects may additionally include that single prior lease
(up to its size when issued). No claim of an RSS cap or hardware benchmark. No
new attempt until the active one settles. Failed attempts retain surviving facts,
never resurrect discarded facts. Success removes only still-present lease items;
late success cannot erase newer queue work or markers added after its snapshot.

Attempt snapshots capture all pending marker objects. Clear a stream marker only
if the same object remains; if it grew while writer ran, retain its full merged
interval for idempotent persistence later. Global marker acknowledgement marks
that exact version clean, never removes the open epoch or proves a baseline;
further losses dirty its replacement. No closure/recovery API here. Missing refs,
wrong/stale attempts and bad order fail before mutation. Staged ref mapping must
be durable before host dispatch; construction does not prove it.

No full-cycle marker SQL, audit/boundary queue, recovery validity, fairness or HA
wiring in this bounded fact-container block. No live caller until these are
complete; capacity failure must never be exposed as silent loss. Existing
acknowledge remains trusted bookkeeping after external durable success.

Five-method plan: admission/overflow/in-flight/marker-version tables; exact
capacity, reserve-only, same-cycle/oversized/high-water boundaries; MC/DC for
introduced compound decisions (or specific inapplicability); generated mixed
admit/lease/retry/ack sequences and partition/accounting invariants; fresh scoped
mutmut plus semantic lifetime/stale-receipt seeds. Changes expected: primitive,
new owner/tests/supplements/config/evidence/handoff. ## Evidence and test mapping

- Focused fact queue suite: 52 tests. Full V3 suite: 1988 tests.
- Ruff lint/format (111 files) and mypy (41 sources): pass.
- Fresh corrected-source mutmut: 547 completed, 388 killed, 159 reviewed equivalents
  (155 exception prose, four local-state/control-flow equivalents), no errors,
  timeouts or untested/skipped/interrupted cases. See FACT_RETRY_QUEUE_MUTANTS.md.
- Semantic supplements: new 15/15; previous pending facts 13/13 and snapshots 10/10.

Decision tables cover state collapse/event FIFO via the shared planner, active
writer ack/retry after loss, grown/unchanged stream marker, changed/clean global,
foreign/duplicate/marker-only attempts and invalid internal application. Capacity
-1/0/+1 includes reserve exactly once; reserve-only budget, metadata growth,
discarded prefix boundary, high-water after discard, same-cycle ordinals, prefix
before/at/after and zero/negative reserve are explicit boundaries.

MC/DC: A = no selected record, B = no stream markers, C = no dirty global marker.
`test_empty_attempt_decision_mcdc` exercises TTT -> reject and FTT / TFT / TTF ->
accept, independently toggling each atom with the other two true. No other new
compound Boolean decision; new remaining checks are sequential single predicates.

Seeded generated mixed state/event streams with worker leases/retries/acks assert
all accepted orders are partitioned into pending, declared loss or acknowledged
work; no discarded order is resurrected, actual shared lease references account
for detached bytes, logical capacity is respected and serialized marker/payload
bytes match exactly. Explicit source-object identity and normal-append no-scan/
no-marker-serialization tests check the implementation constraints.

### Regression before correction

`test_retention_preserves_every_admitted_append_order_without_a_numeric_sentinel`
with cycle IDs -2/-1/0/1: before correction, -2 failed with ValueError from the
new routine's initial `previous=(-1,-1)`. AppendOrder admits signed integer cycle
IDs; the routine cannot impose an undeclared lower bound. Recorded failing run
(one failed, three passed) before replacing the sentinel with None and testing
only an actual predecessor. All four pass after correction. No spec change.

### Commands

```sh
.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3/runtime/test_fact_retry_queue.py --hypothesis-seed=3145 -q
.venv-v3/bin/python -m pytest -p no:cacheprovider -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
.venv-v3/bin/ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
.venv-v3/bin/python tests/v3/mutation_fact_retry_queue.py
.venv-v3/bin/python tests/v3/mutation_pending_facts.py
.venv-v3/bin/python tests/v3/mutation_pending_snapshot.py
```

No live HA, crash/SQL-integrated test or physical hardware benchmark claimed.
