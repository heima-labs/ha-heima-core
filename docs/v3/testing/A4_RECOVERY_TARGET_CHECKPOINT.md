# A4 recovery target checkpoint — 2026-10-22

Planning `0ca57a3`, Layer 0 §§4.1/7.3/7.4 and Layer 2 §2.5. A pure
`RecoveryTargets` owner merges only the accepted target's touched facets,
keeps canonical per-channel snapshots and omits a whole channel whose
merged storage envelope exceeds 8 KiB. A changed endpoint, target contract,
policy or execution fingerprint replaces old facets rather than carrying
them into new semantics. C1 supplies the active policy/fingerprint map at
generation cutover. The command admission result is outside this owner.

`recovery_checkpoint_targets_v1` holds bounded typed envelopes. The
observation replacement and target replacement run in the same SQLite
transaction through the existing checkpoint writer. The checkpoint owner
stages target-only changes without I/O until a tick and retries the exact
failed snapshot before a newer stage. Strict reads reject duplicate JSON
keys, key/envelope mismatch, noncanonical bytes and corrupt content.

The initial tests failed on the missing target owner and SQL preparation
functions. Decision rows: same facet replaces its old anchor/value;
independent facets merge; changed execution semantics discard old facets;
identical input is unchanged; an oversized merged target omits its channel
while peers survive; an exact SQL replay is a no-op and changed replay is
rejected. Boundaries include the 8 KiB envelope, target-only tick, empty
target replacement, rollback after both partitions changed and a failed
writer attempt followed by exact retry. MC/DC varies compatibility fields
and replay identity separately. Hypothesis reverses independent facet
update order and checks the same final snapshot. Five selected mutations
were killed: ignored touched facet, accepted oversized channel, skipped SQL
target write, accepted changed replay and ignored target dirty state.

Focused: 61 passed. Full V3: 3,217 passed with `PYTHONHASHSEED=3145` and
`--hypothesis-seed=3145`. Mypy passed 123 sources; Ruff lint/format and
`git diff --check` passed. Confirmation storage, immediate checkpoint
triggers, active Layer-5 target producers and live HA wiring remain open.
