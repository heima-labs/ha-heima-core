# Overflow admission decision — impact before implementation

Parent `7aa70ac`; upstream `2e51cee`. Standing instruction: commit each completed,
verified block with evidence/handoff. Planning `aa4455a` read-only, CA4-106/107
L6/L8/navigation changes unchanged. Owns L0 §4.2/§4.4/§4.6/§10/§13.

Implement a pure admission plan over immutable queue-index metadata. Return order
references plus canonical stream/global markers and exact byte accounting, never
another fact payload journal. Reuse priority tiers, projections, loss merging and
invalidation operations; caller pre-resolves stream refs through durable staging.
Fact metadata factory validates binding and uses already prepared canonical bytes.
Continuity boundary metadata declares its known earliest affected instant explicitly;
its byte count comes from the owning prepared canonical projection, not a guessed
constant. No boundary schema, source authority or receipt is invented here.

Budget includes fixed 8 KiB global reserve once, queued item bytes and current
per-stream markers. Actual global bytes draw from reserve. Stage 1 drops oldest
superseded states; stage 2 oldest events. Every drop updates merged per-stream loss
bytes, so removing a small record may initially increase usage. If protected
states/metadata alone still cannot fit, replace stream markers by one global epoch
and then drop oldest remaining items until fit. Global opening invalidates at the
incoming coordinator boundary; a later irreducible protected loss advances it.
Ordinary losses during a global epoch extend history without advancing invalidation.

Oversized incoming item is dropped immediately before evicting other entries to
make room for it. An oversized latest state/boundary requires global invalidation;
an oversized event follows ordinary event-loss accounting, escalating only if
protected state/metadata cannot fit. A lower budget is applied by this new admission
check, not by an unsolicited mutation of stored work. No closure/recovery implied.

Plan is independent of applying it to a live writer snapshot. Pending-fact storage
remains unchanged and has no eviction API. Future owner must fence snapshot version,
in-flight lifetime, dropped orders, stale receipts and validity/watermark before
application. No host/SQL/HA wiring in this slice; do not bypass that obligation.
O(n) plan is a reference decision at pressure, not a scan on every ordinary append.

Expected: overflow_admission.py, tests/semantic mutations, config, README/handoff,
evidence. Five-method plan: budget/priority/global/oversized tables; exact byte and
metadata-growth boundaries; MC/DC for compounds; PBT retained+discarded partition,
protected state/latest invariants and exact capacity; fresh scoped mutmut plus
immutable/semantic seeds. No dependencies/SQL/public HA/product policy change.
## Results

- Focused: 49 passed; full V3 suite: 1913 passed (seed 3145).
- Ruff lint and format pass (106 files); mypy pass (40 source files).
- Fresh scoped mutmut: 305 completed, 220 killed, 85 survived; no error,
  timeout, skipped, untested or interrupted mutant. All 85 reviewed: 84 change
  exception prose only, one is algebraically equivalent after marker collapse.
  See OVERFLOW_ADMISSION_MUTANTS.md. All 13 semantic supplements killed.
- Review strengthened multiple-stream byte sums and equality at the incoming
  cycle boundary; no production bug fix or new policy choice was needed.

## Decision and boundary mapping

The parameterized cases cover capacity below/at/above the accounted byte sum;
ordinary tiers, protected loss and marker-only collapse; oversized event versus
latest state/process boundary; active global versus stream snapshots. Tests also
cover reserve-only capacity and growing marker metadata. Existing markers may end
at the incoming cycle instant (an earlier ordinal), never in a future cycle.

MC/DC: in `_LossAccounting.__init__`, A = global exists, B = stream tuple nonempty.
F,F -> accept; F,T -> accept; T,F -> accept; T,T -> reject. T,F/T,T independently
change B; F,T/T,T independently change A. These are valid typed snapshots before
the exclusivity decision, not exception failures from another validation rule.
Other decisions in this module are single predicates or nested checks.

Seeded properties check exact exhaustive/disjoint retained/discarded partition,
retained append order, all latest states/boundaries preserved without global loss,
complete loss extent with global loss, exact canonical marker bytes and capacity.
The oracle does not reproduce priority selection. Explicit examples assert FIFO
priority and merged losses across several streams.

## Reproduction

```sh
.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3/runtime/test_overflow_admission.py --hypothesis-seed=3145 -q
.venv-v3/bin/python -m pytest -p no:cacheprovider -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
.venv-v3/bin/ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
.venv-v3/bin/python tests/v3/mutation_overflow_admission.py
```

No live HA, crash durability, SQL, end-to-end lease reconciliation or slow-hardware
benchmark is claimed. No dependency or public HA contract changed. Live storage
still has no eviction API; the plan must not be applied without fencing.
