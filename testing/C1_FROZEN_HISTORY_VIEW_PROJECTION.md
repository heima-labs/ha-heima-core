# C1 Layer-0 frozen history projection prerequisite

Authority: planning worktree read-only `b74eb49b`, Layer 0 §4.1 and §13, Layer 3 §4.2.
Scope: a pure barrier projection from caller-certified, ordered `HouseFact` captures.
The caller remains responsible for capturing retained state and event streams, proving
in-process observation coverage, source-age gaps and eviction, and distributing the
per-consumer reader. No EventBuffer or unified capture/coverage owner exists yet.

## Decision table

| Staged? | Complete? | Stream | Barrier/order valid? | Read |
| --- | --- | --- | --- | --- |
| No | Any | Any | Any | Reject capture/read |
| Yes | No | Either | Yes | `None` |
| Yes | Yes | Event, empty | Yes | `()` |
| Yes | Yes | State, no at-or-before-start record | Yes | Reject |
| Yes | Yes | State with at most one strict predecessor | Yes | Immutable fact tuple |
| Yes | Yes | Either | No | Reject |

A requirement id belongs to exactly one declaring consumer. Producer `owner_id`
is not treated as consumer authority. Every staged requirement needs exactly one
capture. Captures are checked against their exact stream, increasing append order,
nonregressing fact instants, the barrier instant and its current-cycle ordinal.

## Five techniques

- **Decision tables:** all rows above, plus duplicate, missing and extra captures
  and cross-consumer reads in `test_frozen_history_view.py`.
- **Boundary value analysis:** state predecessor one second after and exactly at
  the 10-second window start; event one second after, exactly at and one
  second before the open start;
  fact at the barrier ordinal and one ordinal beyond it; exactly two
  same-instant transitions at the state window start and two predecessors
  strictly before it; empty complete event versus empty complete state; incomplete empty slice versus complete empty slice.
- **MC/DC:** capture `complete` changes `None` to a fact tuple with the same
  valid state record; stream kind changes empty complete from valid to invalid;
  current-cycle ordinal changes barrier admission with the same instant and
  cycle; declaring consumer changes read authorization for the same id.
  Type/shape validation is a series of independent guards, not one compound
  policy decision.
- **Property-based testing:** Hypothesis generates state records 1–9 seconds
  after the start. None can satisfy a complete timeline alone; adding a record
  exactly at start always makes the same capture valid. Seed 3145, 20 examples.
- **Mutation testing:** temporary source edits restored after each focused run:
  bypassing the state predecessor guard (4 failed), bypassing the ordinal fence
  (1 failed), returning another declared slice from a scoped reader (1 failed),
  admitting the event open-start boundary (1 failed), and allowing multiple state
  predecessors before the window (1 failed). All five selected non-equivalent mutants were killed. No full mutation sweep.

Focused command: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
 tests/v3/runtime/test_frozen_history_view.py --hypothesis-seed=3145`:
14 passed. Ruff and mypy checked the new source; full V3 suite is the primary
integrator's gate. The projection itself is not yet an end-to-end
`FrozenHistoryView` because capture/coverage authority is still absent.
