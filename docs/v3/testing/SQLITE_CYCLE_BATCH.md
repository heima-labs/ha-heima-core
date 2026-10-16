# Atomic cycle fact SQL — impact before code

Parent e63e59f; planning 907fdf2 clean/read-only. Owns L0 §4.1 CycleCommitMarker,
§4.0 append order, §4.2 transaction atomicity, §4.4/§4.6 conservative loss proof,
§10.1 actual mutating-write outcomes. Reuse SQLiteTransactionWriter WAL/FULL,
prepared immutable facts/canonical bytes, EvidenceInstant and persisted-projection
validation. No dependency/public HA/spec changes or V2 migration.

Implement the exact two-field CycleCommitMarker and one composable SQL callable
for a host-supplied sealed cycle's retained facts. Constructor validates same-cycle
strict ordinals and equal fact instants; it cannot prove a complete cycle from an
arbitrary tuple. Full-cycle sealing/audit/loss accounting remains with future host.
Do not assume completed_at equals fact.when: spec does not define that equality.
Every stored non-fact projection stays bounded under Layer1 rules.

Storage design: versioned internal tables keyed by explicit run_id + cycle_id,
and run/cycle/ordinal for facts. Namespace is a storage envelope, not a HouseFact
field or public identity. Host must supply fresh process namespace; counters alone
must not collide after restart. Prepared canonical fact/order BLOB and state/event
kind are stored inline without copying payloads into another journal. No full
schema migration version assigned. This slice does not build the durable latest
state index or historical decoder/query/retention yet; do not wire live admission.

Check existing marker and exact entire row sequence before replay. Exact replay
is a no-op candidate (inserted=False); changed time/kind/bytes/additional/missing
rows reject under the same run/cycle identity. Unmarked pre-existing fact rows
reject as inconsistent. New facts and marker insert in the caller's explicit
transaction, publication only after writer.run returns. Empty cycles insert their
marker and are actual writes. Candidate inserted describes this operation only;
a composed transaction may mutate other metadata, which future health host must
also account. No queue acknowledgement, health update, watermark, baseline or
clean-shutdown authority is inferred inside SQL.

Test design: new/empty/replay/conflict/missing-marker/transaction decision table;
empty/single/multi and same-time sequence/type/ordering boundaries; MC/DC if a
compound production predicate is introduced, otherwise explain absence; generated
cycles/retries and transactional-failure properties; real on-disk WAL/FULL rollback,
reopen and clock-gap composition tests; scoped mutmut plus semantic decorator/
publication/idempotence supplements. ## Results / five-method evidence

- Focused: **36 passed**, full V3 **2098 passed**, Hypothesis seed 3145.
- Ruff lint/format green (120 files), mypy green (46 source files).
- Fresh scoped mutmut: 145 completed, 86 killed, 59 reviewed equivalents (56 error
  prose, three same-length validation-only envelope keys), no errors/timeouts/
  skipped/untested/interrupted. See SQLITE_CYCLE_BATCH_MUTANTS.md.
- Semantic supplements: 11/11 killed, baseline green, named pytest failures only.

Decision table: new empty/nonempty -> rows+marker with inserted=True; exact replay
-> no mutation/False; mismatched completion instant/facts/kind/extra/missing row
-> reject with old durable data intact; unmarked existing facts -> reject; no
explicit transaction -> reject before SQL mutation. Distinct run namespaces can
reuse a cycle id. Marker validation and tuple/order/type failures reject pre-SQL.
Boundary tests: empty/single/multiple records, first ordinal and same-cycle strict
ordering, signed id and numeric-domain/type limits, canonical instant, metadata
budget -1/at/+1 with an independently spelled envelope. No silent time equality or
cycle-id lower bound added.

MC/DC: no compound Boolean decision in the new production modules; all checks are
single predicates or nested checks. No branch/line coverage is mislabeled as MC/DC.
Generated valid state/event sequences test exact order/multiplicity/full original
bytes, replay idempotence and complete rollback under an injected post-write fault,
using real on-disk databases. Explicit triggers fault marker insertion after facts;
post-marker failure before COMMIT also rolls back. Separate reader sees no result
before COMMIT. Clock-gap and cycle metadata compose in the same transaction and
both vanish on injected failure; reopen and retry prove the durable boundary.

Initial fault-injection fixture expected OperationalError from a SQLite RAISE
trigger; SQLite correctly raises IntegrityError. Corrected the fixture to expect
the two deliberately injected error classes. No production fix required.

```sh
.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3/storage/test_sqlite_cycle_batch.py --hypothesis-seed=3145 -q
.venv-v3/bin/python -m pytest -p no:cacheprovider -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
.venv-v3/bin/ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
.venv-v3/bin/python tests/v3/mutation_sqlite_cycle_batch.py
```

No live HA, power-loss/fsync hardware benchmark or full-cycle ownership integration
claimed. This batch must not be wired before complete-cycle sealing and ordered
loss/audit/validity/source-ref accounting exist. No implicit health recovery.
