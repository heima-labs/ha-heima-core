# LSb-2b terminal facts and bootstrap reconciliation

CA4-186: the cutover plan compares the predecessor and successor composed state
claim inventories, including Actuator channels and semantic resolver outputs.
The swap snapshots each removed claim's predecessor registration source and the
last live route fingerprint, then the first new-generation cycle emits one
`available=False` fact through the coordinator's order and durable queue. A
retained claim receives no terminal. The terminal is emitted even when that
first cycle is triggered by a deadline. Tests cover Sensor removal and
relocation, Actuator channel removal, Fusion route and fingerprint retention,
resolver removal, and a subsequent swap without repetition (S1–S5).

CA4-187: startup enumerates durable state loss-stream bindings and reads one
latest committed fact per stream through the existing history index. A strict
canonical projection extracts only identity, availability and `FactSource`;
the old value needs no active decoder. The active composition filters owned
keys. Available orphan keys get one terminal in the first cycle; an unavailable
latest record suppresses the next restart. Tests cover commit-to-cycle crash,
second restart, modeled code-upgrade resolver invalidation, active keys and no
orphans (S1–S5), plus uncommitted rows and malformed metadata.

D-LS-6: every active stream ref is `<family>.` plus SHA-256 of canonical JSON
`[kind, fact_type, where.key]`. Relocation changes the ref; rebuilding the same
composition reproduces it. The bootstrap reader uses durable bindings only to
enumerate old state keys, never to derive a new active ref. The plan now carries
`changed_actuators`, and the HA adapter uses it and
`emit_initial_unavailable_presence` instead of recomputing them.

Mutation (one C-08 run, before the final focused additions): 572 killed, 156
survived, including 27 message-only. Triage covered the changed decision lines.
Focused tests added afterward killed representative survivors for forced
terminal assertion, full composed claim retention, Fusion route retention,
duplicate-key rejection and user actor preservation; each was checked with its
mutant manually. Remaining survivors in the selected functions were unchanged
cycle branches, diagnostic label changes, no-op type casts, or branches for
persisted multi-room facts that the current canonical fact writer cannot encode.
The last SQL reader adjustment followed the mutation snapshot; focused reader
tests cover committed latest selection and old-value independence.

Final V3 gates: 5,302 passed; Ruff format/check, mypy (310 source files), code
economy, diff check and CA4-186/187 scenario coverage passed.
