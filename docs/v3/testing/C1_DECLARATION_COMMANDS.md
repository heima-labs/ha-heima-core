# C1 panel declaration command preparation — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.9 and Layer 8 §13 acceptance
(CA4-121). A trusted backend command boundary accepts residents or HA
administrators, including a guest who is an HA administrator. It starts each
declaration at the supplied save instant, uses staged guest-room defaults
when no explicit rooms are supplied, requires a future end for planned
absence, and prepares an end only for an active declaration at its current
revision. The function prepares immutable data; persistence, operation-id
idempotency, end audit and HA websocket ingress are separate owners.

## Five-method evidence

- **Decision table:** resident/admin/guest-admin accepted; guest and unclassified
  non-admin denied. Guest stay defaults, explicit rooms and empty rooms are
  distinct. Planned absence with no end, guest rooms or a nonfuture end
  rejects. End command accepts current revision and active instant; stale,
  unauthorized and inactive variants reject.
- **Boundary values:** save instant equals start, strictly inside active
  interval, or equals end; missing versus one explicit guest room; revision
  current versus one behind; end equals start versus later.
- **MC/DC:** resident role and HA admin flag independently change permission.
  The stale-revision predicate and active-time predicates have independent
  counterexamples. Unknown-room membership and input shape are separated.
- **Property-based:** for any minute 1–59 after the start in a two-hour
  declaration, ending preserves the original start, sets the exact save
  instant as end and increments revision once. Hypothesis seed 3145.
- **Mutation testing:** temporary changes of role `and`→`or`, revision
  `!=`→`==`, and start boundary `<=`→`<` killed by the focused suite
  (7, 2, 1 failures). Bytecode was disabled and purged before/after each.

Focused command suite: 9 passed. Full V3 suite: 3,595 passed, seed 3145,
with two benign pytest rewrite warnings. Ruff lint/format, mypy for 170
source files, and diff check passed.
