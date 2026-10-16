# Accounted continuity watermark SQL — 2026-10-16

## Impact and implementation choice

Parent 86f3542; planning 907fdf2 clean/read-only. Layer 0 §4.4 requires a durable
watermark only after every obligation through the chosen observation barrier has
committed or has an acknowledged loss declaration. Independent audits and producer
construction blockers count. §4.1 requires bounded immutable normalized metadata;
§4.2 supplies end-of-cycle writes, and §10.1 excludes no-op commits from persistence
health recovery. No specification, dependency, HA API or V2 behavior change.

The full writer/receipt/accounting owner is not implemented. This bounded slice
supplies its SQL prerequisite using existing continuity_barrier_accounted and
SQLiteTransactionWriter. It does not invent a sequence namespace or persist a
process-local sequence as cross-run proof.

New storage/sqlite_continuity_watermark.py:

- Schema preparation requires an explicit worker-owned transaction. One versioned
  internal table, continuity_watermark_v1, admits only slot=1 and a non-null canonical
  observation string. It does not assign a global schema/migration version.
- compose_accounted_watermark takes the existing explicit barrier, resolved ranges,
  previously accounted prefix, inventory completeness and producer blocker. It
  returns None for unresolved accounting, rejects malformed evidence, and constructs
  a write only on a complete prefix. A copied barrier supplies the same observation
  to both the check and the resulting operation.
- ContinuityWatermarkWrite validates canonical EvidenceInstant and a flat bounded
  PersistedProjection. Inside an explicit transaction it validates existing storage,
  inserts/advances one row, rejects regression and returns a no-op for exact replay.
  Canonical instants compare lexically without precision loss or clock sampling.
- Frozen/slotted ContinuityWatermarkResult(observed_at,advanced) is a candidate until
  writer.run returns after COMMIT. advanced=False describes this operation only:
  a composed transaction can still mutate other durable state. The future health
  host must classify the complete actual transaction, not this flag alone.

A singleton timestamp is the specified bounded watermark, not a fact, clean-shutdown
marker, observation-coverage result, recovered key or global closure. SQL operations
compose under the existing writer; no new connection/thread, timer or I/O in pure
composition. Repeated schema staging remains separate from runtime observations.

The new direct operation constructor checks shape, not receipt authority. The future
serialized owner must use matched durable evidence and retain exact attempts for
uncertain outcomes. Its ledger/phase inventory and outside-cycle 60-second scheduling
remain pending. Monotonic storage rejection is a defensive internal guard; the host
must not dispatch stale observations as permission to regress a persisted boundary.

## Decision table and boundaries

42 focused instances include these rules:

| Condition | Expected outcome |
| --- | --- |
| complete inventory, written or loss_declared full prefix | proposed write |
| incomplete inventory, pending or loss_pending obligations | no operation |
| later fact receipts with an independent audit hole | no operation |
| producer blocked before/at observation | no operation |
| producer blocked after observation | current prefix can pass |
| empty fully accounted acceptance period | advance without inventing a fact |
| no stored watermark | insert, advanced=True |
| observation = existing watermark | exact no-op, advanced=False |
| observation < existing watermark | reject; durable row unchanged |
| observation > existing watermark | update one row, advanced=True |
| malformed persisted timestamp | reject without normalization/overwrite |
| no explicit transaction | schema/write reject |
| failure after facts, at watermark or before COMMIT | no partial fact/marker/watermark publication |
| COMMIT succeeded but worker raises | reopen/exact retry reconciles existing value |
| durably declared queue loss | accounting can pass; history remains incomplete |

BVA covers prior timestamp -1/at/+1 µs; producer blocker -1/at/+1 µs; zero and
nonzero empty prefixes; missing independent position between written ones; primitive
boolean vs None/int/string; noncanonical time/offset; schema slots 0/1/2 and null
instant. Existing accounting tests retain sequence-range and full-vs-intake evidence.

MC/DC: the new production module introduces single nested predicates, no compound
Boolean decisions. The reused accounting gate's final conjunction retains its
existing independent-condition evidence in CONTINUITY_ACCOUNTING.md. No branch
coverage is mislabeled MC/DC.

Properties generate observation/replay/regression sequences against a separate
maximum-observation invariant and actual on-disk state. After every operation there
is exactly one correct row, with no regression. Stale-operation errors reopen the
writer as required by existing fail-closed transaction semantics. Hypothesis seed3145,
30 examples, shrinking enabled, no machine-dependent property deadline.

## New-slice review correction

The first composition used the barrier again after the accounting helper copied
it. A supported subclass could expose observation 0 during checking and observation
20 during construction, crossing a known producer blocker at 10. The new regression
failed before the fix for that exact mismatch. Composition now captures one validated
base barrier and uses it for both operations. This defect was in new uncommitted
code, not attributed to the preceding production commit. No changes to the existing
accounting gate were necessary.

## Verification and scope

- Focused final file: 42 instances in the full run (initial focused 35, then 39 after
  owned-barrier correction; final three schema boundary instances added).
- Final temporary mirror full V3: **2,198 passed**, 14.58 s, seed3145. Repeated
  successfully in the actual implementation worktree: **2,198 passed in 15.29 s**;
  Hypothesis storage in /private/tmp, no fallback warnings. Ruff/format/mypy and
  diff check also pass in the actual worktree.
- Ruff lint/format: passed, 130 files; mypy: passed, 49 source files.
- Fresh final mutmut: **72 total, 52 killed, 20 reviewed equivalents**, no timeout,
  error or skipped; 9 supplementary semantic/decorator/schema mutants killed after
  a clean baseline. Exact diffs in SQLITE_CONTINUITY_WATERMARK_MUTANTS.md.
- No HA/Pi/live scheduling test, common writer host, audit/continuity inventory,
  queue-loss storage, baseline validity/recovery or epoch closure is implemented by
  this slice. No planning edits, push or deployment. Mass-eviction latency stays the
  accepted known limitation, with no further optimization in this task.

Commands (native workspace .venv-v3):

```sh
python -m pytest -c pytest-v3.ini tests/v3/storage/test_sqlite_continuity_watermark.py --hypothesis-seed=3145 -q
python -m pytest -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
python tests/v3/mutation_continuity_watermark.py
ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
```

Next: common writer dispatch/settlement and independent complete-prefix accounting
inventory, then source-ref/loss durability and latest-value validity/recovery. A
watermark SQL candidate cannot substitute for any of that evidence.
