# Durable per-key baseline validity primitive — 2026-10-17

Planning Layer 0 §4.6 makes every state key invalid after a global overflow
until a fresh assertion after the latest invalidation is durably acknowledged.
`BaselineSeedWrite` stores only a key-to-fact reference. It requires a state
assertion after the invalidation append position and instant, the exact latest
persisted global marker, and matching bytes in a committed cycle fact row.
`baseline_seed_current` compares the seed generation to the latest persisted
invalidation and requires the referenced committed state fact. A later
invalidation or a new epoch makes the old key noncurrent without a per-key
invalidation scan. A later acknowledged seed supersedes an older one; replay of
the older seed cannot roll it back. Unavailable state assertions remain eligible
under the same upstream producer validation. No fact payload is duplicated.

The global-epoch writer now requires a newly opened epoch's invalidation
position to follow all earlier epochs. This is necessary for the latest epoch
query to identify one current generation. Existing same-position test fixtures
were updated to use a genuinely later epoch; same-cycle later ordinal is valid.

The operation is **not connected to live HA or the retry queue**. Its caller
must compose `CycleFactBatchWrite` and the seed write in the same transaction,
then acknowledge both only after matched COMMIT settlement. The SQL primitive
checks the fact row but cannot prove it was inserted by the same callback when
called alone after an older commit. The future owner must also schedule fresh
eligible keys fairly, retain source/generation authority, and never treat this
metadata as a live observation or a historical coverage watermark. The global
closure admission race remains unresolved; this slice does not use its close
operation or claim complete coverage.

## Five-method evidence

- Decision table: state fact plus exact current epoch and committed cycle row
  seeds; missing/mismatched fact, event kind, stale epoch, position before or at
  invalidation, and earlier instant reject. Exact replay is inert; newer seed
  replaces, older retry cannot roll back, same position from another run
  conflicts. Missing epoch/key or later invalidation reads noncurrent; separate
  keys recover independently. A failed transaction rolls fact and seed back.
- Boundary values: seed at invalidation position rejects; next ordinal at the
  same instant succeeds; instant before invalidation rejects. A new epoch at
  the same position rejects; next ordinal of that cycle succeeds. Zero epochs
  or zero seeds returns noncurrent. A corrupt seed at the invalidation position
  and invalid global loss extent cannot be certified.
- MC/DC: new-epoch admission varies previous-row presence and position order;
  seed eligibility varies append position and instant separately; current-seed
  decision varies row presence, generation match and post-invalidation position
  separately. Missing and wrong-payload SQL rows test the fact comparison;
  an event candidate rejects before SQL. Tests use actual SQLite transactions.
- Property based: 20 Hypothesis examples, seed 3145, generate two increasing
  cycle positions and show that the newer seed wins, an older replay is inert,
  and the persisted reference remains at the newer position.
- Mutation: mutmut 3.8.0 in an isolated source/test copy; only the new module
  and changed global-epoch module, three focused test files, seed 3145, four
  children. Initial 300 mutants: 238 killed, 62 survived. Tests added for no
  epoch, same-instant later append, same-cycle later epoch, corrupt seed
  position and corrupt global extent. Fresh final run: **245 killed, 55 reviewed
  equivalents**, zero timeout/error/skipped/untested. The 25 new-module
  survivors are 24 exception-message mutations and one change to a
  validation-only `AppendOrder.cycle_id` whose replacement remains a valid
  integer under the stored schema and is not used as a result. The 30
  global-epoch survivors are the 28 previously reviewed equivalents plus two
  new error-message mutations.

Final full V3 suite: 2,357 passed; Ruff lint/format, mypy and diff check passed.
No HA, hardware or live persistence target was exercised.
