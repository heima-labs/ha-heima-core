# LSb-2c recovery snapshots and Casa episodes

Layer 2 §2.5 and Layer 0 §7.4: each successor composition write runs the
resolved candidate Recovery channel identity map in the same SQLite transaction
as its manifest. Durable targets survive only when `(actuator_id, channel)`,
execution fingerprint and policy match. Removed channels, `never`, changed
fingerprints (including HA endpoint changes) and policy changes delete the old
snapshot. The callback runs only for a newly inserted generation, preserving
the composition writer's idempotent replay. The existing A4 Recovery owners
remain separate mechanisms; their production activation is outside LSb-2c.

Layer 4 §8 and §9.3: the cycle swap constructs a new Casa episode owner, then
copies `last_available` and gap state only for retained resolver ids with equal
execution fingerprints and no impacted Layer-2 input key. A changed or removed
resolver starts without a baseline. An unchanged resolver preserves its gap and
can emit a reconciled episode at a later available transition.

Focused tests cover the real successor commit removing an incompatible durable
target, the durable match/mismatch matrix, and Casa retain/reset at a swap.
Full V3 gates: 5,307 passed; Ruff format/check, mypy (310 files), economy and
diff check passed. No CA4 scenario id is assigned to this LSb-2c slice.

C-08 mutation: one completed run selected the Casa retain and durable target
invalidation decisions: 31 killed, 3 survived, of which 2 changed messages only.
The remaining `continue`→`break` survivor exposed a missing two-channel case;
the focused matrix now includes a matching first channel and a stale second one.
The copied mutant fails that case as expected. The successor callback itself is
transaction wiring, exempt from C-08; its behavior is covered by the real commit
test. A first preflight failed because mutmut's copied active-cycle module was
stale; it reached no mutants and was refreshed before the completed run.
