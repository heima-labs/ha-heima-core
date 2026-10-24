# C1 Layer-2 cutover plan — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §§2.5/5.8 and Layer 0 §4.7. After
the candidate comparison, a pure plan enumerates the new `previous_cycle`
declarations, affected old/new memory keys, Fusion ids whose ephemeral
dwell/grace state must reset, unaffected Fusion ids whose state may be
retained, old timer ids to cancel, force-write and terminal state addresses,
and the zero-tracked presence activation handoff. The plan has no scheduler,
state-coordinator or durable side effect. A committed lifecycle owner must
still apply it between cycles and rearm retained deadlines safely.

## Five-method evidence

- **Decision table:** unchanged Formula self-memory retains its declaration
  and Fusion state; changed upstream Sensor invalidates that key, resets the
  Fusion and cancels its old timer; removing the rule drops the declaration
  and cancels the old timer. Zero-tracked presence remains an activation task.
- **Boundary values:** no active candidate, zero previous-cycle declarations,
  one self-memory declaration, and zero through five current-cycle Fusion
  descendants.
- **MC/DC:** active candidate present versus absent independently determines
  old declarations; an impacted Fusion versus an unchanged one independently
  selects reset versus retain; a removed Fusion selects cancellation without
  entering the new reset set.
- **Property-based:** generated dependency-chain lengths 0–5 preserve the
  relation between impacted descendants, reset ids and forced rewrite count;
  seeded Hypothesis examples shrink.
- **Mutation testing:** deleting declarations, invalidations, retention and
  timer-cancellation selections each failed the focused self-memory test.
  Probes disabled and purged bytecode.

Focused registry tests: 14 passed. Full V3 suite: 3,635 passed with seed
3145 and no-deadline Hypothesis profile; two benign pytest rewrite warnings.
Ruff lint/format, mypy for 174 source files and diff check passed. No live
HA or atomic activation test was run.
