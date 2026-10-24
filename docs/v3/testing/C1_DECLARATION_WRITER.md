# C1 declaration writer handoff — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.9, Layer 8 §13, and the approved
serialized SQLite worker boundary. `HouseholdDeclarationWriter` dispatches a
typed declaration SQL operation through the shared writer host, matches its
completion and exposes a result only after settlement. A changed database
returns a committed outcome; an exact retry returns the stored result as a
no-op. A failed command remains retained until explicit retry or abandonment.
After abandonment the caller explicitly requests host recovery for the next
command and owns the health/audit disposition. This owner does not yet expose
an HA websocket command or publish a fact.

## Five-method evidence

- **Decision table:** first create, exact retry, concurrent dispatch refusal,
  failed conflicting create, unrelated command refusal while retained,
  explicit abandonment and recovered next command each have assertions.
- **Boundary values:** zero versus one active writer attempt; first durable
  revision versus any exact retry; matched completion versus pending attempt;
  retained failure versus released failure.
- **MC/DC:** active attempt, retained command and retry flag independently
  affect dispatch. Completion error controls retention/result publication;
  mutation of retention is observed directly.
- **Property-based:** 1–10 repetitions of one exact operation create exactly
  one durable revision and one mutating outcome, with shrinkable Hypothesis
  examples and seed 3145.
- **Mutation testing:** forcing `mutated=False`, suppressing failed-work
  retention, and retaining `_pending` after success were killed by focused
  tests (2, 1 and 3 failures). Bytecode was disabled and purged for each probe.

Focused writer tests: 3 passed. Full V3 suite: 3,605 passed, seed 3145,
with two benign pytest rewrite warnings. Ruff lint/format, mypy for 172
source files, and diff check passed.
