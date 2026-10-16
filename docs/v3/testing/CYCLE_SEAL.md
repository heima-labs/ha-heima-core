# Full-cycle append seal — impact before code

Parent f1f561e; planning 907fdf2 clean/read-only. Read root instructions, workflow,
registry L0-STATE-HISTORY/FROZEN-HISTORY/OBSERVATION-COVERAGE/RETRY-QUEUE and L0
§4.1 intake vs full end boundary, §4.2 same-cycle append sequencing, §4.4 audit
accounting, §4.6 full-boundary global closure. Existing sole allocator is
StateAcceptanceCoordinator, with synchronous forwarding required from its caller.
Do not create a second ordinal allocator or another fact payload queue.

Introduce exact CycleInputBarrier shape (canonical validated flat projection),
frozen once via explicit coordinator capture, idempotent on repeated capture. Its
max ordinal remains fixed while later state/event/audit owners share the existing
allocator. complete_cycle requires active cycle/generation and a captured intake,
closes allocation and returns factory-only CompletedCycleBoundary containing the
input barrier and final ordinal. It is a declaration by the trusted phase owner
that execution is complete, not proof of fresh complete HA intake, forwarding,
durable acknowledgement or global closure. end_cycle remains abort/cleanup and
returns no completion object. Empty cycles explicitly capture ordinal zero.

Add compose_loss_free_cycle to existing SQL batch module: require the sealed full
boundary and precisely ordinals 1..final in the original prepared tuple, same cycle
instant and id. No implicit gap exemptions, no intake-only seal or large range
allocation. Reject an omitted state/event/audit or failed allocator reservation;
caller must use future complete loss/continuity accounting path for gaps. Return
existing SQL operation with original immutable refs; marker completed_at is an
explicit caller instant, not silently equated with the input instant. No other
schema changes, source-ref mapping, latest index, dispatcher, baseline validity,
clean shutdown, HA or L6/L8 code in this block.

Five-technique plan: capture/append/complete/abort/generation-change decision table;
zero/one/multiple/intake-vs-late/same-instant ordinal and malformed metadata boundaries;
MC/DC if compound production decisions added, otherwise state absence; generated
late state/event allocations and full-vs-partial compositions with real SQLite;
scoped mutmut all changed modules and immutability/final-boundary supplements.
Preserve existing state admission/generation fencing and automatic verified commits.
## Results and technique mapping

- Focused cycle-seal tests: **32 passed**; full V3: **2130 passed**, seed 3145.
- Ruff lint/format green (123 files); mypy green (47 source files).
- Fresh scoped mutmut: 479 completed, 304 killed, 175 reviewed equivalents
  (168 prose, seven local-state/envelope equivalents), no errors/timeouts/skips/
  untested/interrupted. See CYCLE_SEAL_MUTANTS.md.
- Semantic seeds: new 10/10, existing state-acceptance 14/14 killed.

Decision table: open/current/captured -> complete; missing capture rejects without
closing; foreign/closed/current-generation mismatch rejects; abort works with or
without capture and after invalidation; repeated capture is the same immutable
intake; later allocations remain legal until completion, never after it. Normal
completion and abort both reset intake for the next cycle. Reentry through the
active-generation reader rejects under the existing mutation guard.

Boundaries: zero/one/multiple orders, capture before/all/among appends, unchanged
states without allocation, duplicated events, malformed/negative/unsafe ordinals,
unsafe cycle id, invalid time, final boundary before intake, missing/shifted/
wrong-cycle/wrong-instant tuples and intake-only objects. A final ordinal outside
the canonical domain rejects before closure; a live context can still abort.

MC/DC: new production logic uses single predicates/nested checks, no new compound
Boolean decision. No ordinary branch coverage is labeled MC/DC. Existing predicate
behavior is retained and its prior evidence is not weakened.

Properties generate late state changes/unchanged states and repeated events before/
after capture, using existing real generation fixture builders. Assert frozen
intake, final count equals actual prepared appends, contiguous original orders,
immutable reference sharing and rejection of omitted final records. Real on-disk
SQLite tests compose sealed empty/nonempty cycles through existing WAL/FULL writer,
then verify full rows/marker and exact no-op replay. Source imports no HA or I/O
into coordinator. Capture/complete retain only constant-size metadata; composition
scans existing provided tuple, not an allocated range up to a fabricated ordinal.

```sh
.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3/runtime/test_cycle_seal.py --hypothesis-seed=3145 -q
.venv-v3/bin/python -m pytest -p no:cacheprovider -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
.venv-v3/bin/ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
.venv-v3/bin/python tests/v3/mutation_cycle_seal.py
.venv-v3/bin/python tests/v3/mutation_state_acceptance.py
```

No new source bug found. Corrected invalid synthetic-event correlation fixture
before green campaign; strengthened next-cycle reset verification. No SQL schema/
dependency/public HA contract change, planning edits, live test or hardware benchmark.
This is allocator closure, not evidence of correct phase scheduling, forwarded
payload authority, fresh full HA intake or acknowledged independent obligations.
