# Critical review — persistence foundations, 2026-10-16

## Scope and baseline

Reviewed implementation HEAD `e1c6de4`, especially `7c77c49` (fact retry queue),
`e63e59f` (runtime/persistence health), `f1f561e` (atomic cycle SQL), and `e1c6de4`
(full-cycle allocator seal/loss-free composition), including their existing tests
and callers. Planning `907fdf2` was clean and read-only. Owning contracts: Layer 0
§4.1/4.2/4.4/4.6 and §10.1 (CA4-110). No implementation or test changes in this review.

## Confirmed finding — P1: pressure admission performs seconds of synchronous work

Location: `runtime/fact_retry_queue.py:113`–119, and
`runtime/overflow_admission.py:55`–62 (paths under `custom_components/heima/v3/`).

Every overflowing admission snapshots all pending references, then constructs an
OverflowEntry for every pending fact. Each entry creates/serializes a StreamQueueLoss
in fact_queue_loss and again in OverflowEntry.__post_init__, even for facts which
will remain queued. The planner and retention application then scan/rebuild indexes.
There is no yield in this serialized admission path. At sustained saturation this
work repeats for every new item, although ordinarily only one or two old items need
removing. There is no I/O wait in the reproducer: this is CPU work.

Measured with native workspace Python 3.14.5 on this arm64 host, small valid event
facts (one registered stream), using the real public queue admission methods:

| Pending records | Approximate capacity | Median pressure admission |
| --- | --- | --- |
| 100 | 50,284 bytes | 3.66 ms |
| 1,000 | 430,085 bytes | 36.32 ms |
| 5,000 | 2,122,085 bytes | 178.27 ms |
| 20,000 | 8,477,086 bytes | 726.85 ms |
| 79,144 | 32 MiB | 2,871.87 ms |

First four medians use four consecutive new events; 32 MiB measurements were
2,872.34 / 2,871.87 / 2,868.54 ms. That queue contained 33,554,142 accounted bytes
before pressure (capacity 33,554,432). Fact construction was outside each timed
admission. These are local exploratory measurements, not Raspberry Pi benchmarks
or an approved numerical latency threshold.

A deterministic instrumented admission with 5,000 pending events invoked
StreamQueueLoss.projection **10,008 times**. A separate cProfile run attributed
0.624 s of 0.639 s profiled admission time to rebuilding the metadata entries;
profiling adds overhead, so use the unprofiled timings above for latency.

Impact: Layer 0 §4.6 requires overflow never to block admission, a cycle or an HA
command; CODE_RULES forbids heavy CPU work in HA's event loop. This synchronous
primitive is not ready for live coordinator/HA wiring. The ordinary O(1) append
path does not solve the failure mode when storage is down and the queue is full.
No actual HA stall is claimed: the live host does not exist yet.

Fix direction: retain validated queue metadata at admission, maintain eviction
indexes/byte accounting incrementally, and serialize actual new/changed loss markers
only. Removing duplicate serialization alone is not proof that the remaining full
scans are safe. Preserve append ordering, loss accounting, protected-state/global
fallback semantics and active-lease identity; do not move live mutable queue
ownership to an executor or add a second payload journal as an incidental fix.
Verify with a deterministic structural regression and repeated full-budget pressure
measurements, in addition to the required five-method behavioral testing. This
finding concerns implementation; no new product/spec decision was identified.

### Reproducer

Run from the implementation worktree with `.venv-v3/bin/python -B`:

```python
from time import perf_counter
from tests.v3.runtime.test_fact_retry_queue import item, queue

q = queue(32 * 1024 * 1024)
n = 1
while True:
    incoming = item(n, kind="event", text=0)
    if q.accounted_bytes + incoming.byte_size > q.capacity_bytes:
        break
    q.admit(incoming)
    n += 1
for k in range(3):
    incoming = item(n + k, kind="event", text=0)
    start = perf_counter()
    q.admit(incoming)
    print(perf_counter() - start)
```

## Other reviewed behavior and remaining scope

No additional confirmed functional defect was found in the reviewed health
transition/state rules, cycle completion/ordinal checks, exact SQL replay or
transaction atomicity under the documented trusted-owner interfaces. This is a
scoped review, not proof of complete integration.

The common writer host/receipt settlement, independent audit/continuity inventory,
durable loss/ref mapping, latest-value validity and progressive recovery are still
pending. Their absence is already documented and is not classified as a regression
in these primitives. In particular allocator sealing is neither full phase-execution
proof nor an acknowledged continuity/recovery barrier.

## Verification this turn

- `.venv-v3/bin/python -B -m pytest -c pytest-v3.ini -p no:cacheprovider -q`:
  **2,130 passed in 11.04 s**. 190 Hypothesis warnings: sandbox made the default
  example database unusable, so Hypothesis used an in-memory database; tests ran.
- Ruff lint with `--no-cache --config ruff-v3.toml`: passed.
- Ruff format check with the same configuration: 123 files already formatted.
- Mypy with `--config-file mypy-v3.ini` and cache in `/private/tmp`: passed, 47 sources.
- Pressure timing, projection-call instrumentation and cProfile reproductions above.
- No fresh mutation campaign: no source/test changes. Prior campaigns remain evidence
  for their own scopes, and do not establish pressure-path responsiveness.
- No live HA test, Raspberry Pi measurement, planning edit, push or deployment.

Next action: correct P1 pressure admission before wiring the queue to the live
coordinator; demonstrate the regression before the fix and retain all existing
behavioral/lease/health/cycle invariants. Review documentation remains uncommitted;
implementation HEAD stays `e1c6de4`.

## Follow-up — incremental fix verified, 2026-10-16

The developer approved incremental reference indexes. The verified follow-up in
INCREMENTAL_OVERFLOW.md removes repeated full snapshots/rebuilds and hypothetical
loss serialization from live steady pressure. Full suite: 2,156 passed; all five
techniques recorded. Review/handoff docs are included in the automatic code commit.
The original finding remains valid for e1c6de4. Repeated 32 MiB pressure now measures
~0.031 ms locally. Mass removal remains an open latency concern (~307 ms for a
64 MiB -> 32 MiB budget reduction); this is not full HA/Pi responsiveness evidence.

## Subsequent developer decision — 2026-10-16

Further mass-eviction optimization is deferred. Keep 5639c41; the local ~307 ms
budget-shrink measurement is an accepted known limitation, not an integration
blocker. Future HA/slower-hardware tests will assess duration and frequency; revisit
if operational delays are observed. No source change, new latency threshold,
Raspberry Pi guarantee or altered eviction/loss policy is implied. See the latest
WORKING_CONTEXT decision for the next persistence task.
