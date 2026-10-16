# Pending snapshot fences — impact and test plan

Parent `74e7d08`. Planning `aa4455a`, read-only; Claude's CA4-106/107 changes and
untracked CA4-108 review observed, no current L0 changes. Read L0 §4.2/4.4/4.6 and
registry dependencies L0-STATE-HISTORY/L0-OBSERVATION-COVERAGE. Reuse pending queue,
prepared facts, high-water and lease identity. No second payload journal, SQL or HA
contract. This is the prerequisite for applying an overflow plan against exactly
the state it examined, not live application itself.

Design: opaque per-container revision token replaces counter/owner ID pair. A
snapshot captures token plus immutable fields. Successful append, budget publication,
lease, retry or acknowledgement rotates token; read-only and rejected operations do
not. Two identical snapshots from different owners cannot authorize one another;
returning to equal content after retry/budget restore cannot revive an old token.
No token is a durable receipt. require_snapshot is a serialized coordinator check;
caller must not yield between check and future application. Stream/global marker
owner will need its own joint fence before wiring complete overflow admission.

Expected files: pending_facts.py, test_pending_snapshot.py, semantic supplement,
README, handoff and evidence. Test all transitions and rejected operations (decision
tables), exact budget and empty/drained high-water boundaries, generated operation
sequences and cross-owner/replayed snapshot rejection. No compound decision is
introduced: type then token checks are separate. Mutation campaign scoped to
pending_facts.py plus explicit snapshot immutability/transition invalidation seeds.
## Test mapping and results

Decision table: successful append, changed/same budget publication, lease, retry,
acknowledgement invalidate; reads, failed capacity, invalid order/budget/end/lease/
snapshot type preserve. Foreign owner always rejects, including empty queues.
Budget boundary -1/0/+1 checks success-dependent invalidation. Drain-to-empty keeps
high-water. Returning to equal content after budget restore/repeated retry does
not revive a token. The snapshot shares fact objects and counts in-flight bytes.
MC/DC: no new compound Boolean decision in production; sequential type and identity
checks tested independently. Existing compound branch behavior unchanged.
Property (Hypothesis seed 3145): generated append/budget/lease/retry/ack/read
sequences accept exactly views of the current coordinator state, and reject every
view from a prior successful mutation. Oracle tracks external operation count,
not internal revision tokens. No timing threshold.

- Focused snapshot tests: 23 passed; complete V3: 1936 passed.
- Ruff lint/format green (108 files); mypy green (40 source files).
- Fresh scoped mutmut: 279 completed, 198 killed, 81 equivalent prose survivors;
  no error/timeout/skipped/untested/interrupted. See PENDING_FENCES_MUTANTS.md.
- New semantic seeds 10/10 killed; existing pending-fact seeds 13/13 killed.

```sh
.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3/runtime/test_pending_snapshot.py --hypothesis-seed=3145 -q
.venv-v3/bin/python -m pytest -p no:cacheprovider -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
.venv-v3/bin/ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
.venv-v3/bin/python tests/v3/mutation_pending_snapshot.py
.venv-v3/bin/python tests/v3/mutation_pending_facts.py
```

No new dependencies, persisted schemas or HA public contracts. No live/hardware/
crash test claimed. Snapshots are temporary reference views and must be released
by their decision owner; they are not an additional retained payload journal.
