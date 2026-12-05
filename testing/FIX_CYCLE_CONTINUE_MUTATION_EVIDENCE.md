# FIX-CYCLE-CONTINUE mutation scope

The changed backlog dispatch, discard routing and flush methods produced 279
selected mutants. Focused `mutmut run` with the active-cycle, apply and baseline
test modules killed 221; 58 survived. The triage script classified 40 as
message-only. The first unscoped stats attempt scanned the whole V3 suite and
was interrupted; the completed run used focused test selection. The final
test copy and selected mutants were rechecked after strengthening assertions.

Non-message survivors were investigated by rule:

- Flush return-value changes (2): `_persistence_phase`'s caller ignores its
  Boolean. A false result still leaves the backlog queued and schedules retry.
- Discard-routing call changes (2): `None` and omitted `False` are falsy in
  `register_global_loss`; the current owner's call omitting its explicit
  default remains `True`. Mutations to `True` on the prior owner were killed
  by the ownership assertion.
- Backlog default retry flag (1): the sole production call passes the flag.
- Unavailable/mixed-owner guard changes (4): valid cycle creation and serial
  execution cannot construct those states; no test for forged private owners.
- Lease comparison changes (4): the length check and strict zip both reject
  mismatched membership; removing one strictness check alone is equivalent.
- Forgotten-boundary defaults (4): owners is nonempty; `1` for an absent
  forgotten boundary does not change accounted membership in valid backlogs.
- Retry with `None` on a synchronous dispatch exception (1): that exceptional
  path blocks the owner before another lease; ordinary durable failures return
  a matched completion and use the tested retry path.

Decision table: fact write succeeds/fails, gap boundary succeeds/fails, closure
succeeds/fails, and an older marker is retained/discarded. Tests cover each
reachable branch and keep later cycles running on failures. Boundary checks:
one versus multiple queued cycles, empty versus pending backlog, and an older
cycle's marker loss. MC/DC: the changed pending-backlog watermark conjunct is
exercised with backlog empty/nonempty; preexisting producer blockers have their
own tests. The generated owner-suffix property checks retained/forgotten items
and monotonic pending membership across two arbitrary boundaries (seed 3145).
