# S2b-1 — Reaction replacement

The archived `configuration_generation_id` is assigned only to a replacement.
It includes the predecessor Layer-5 generation ref as well as the new compiled
configuration and plan fingerprint. Thus an identical revalidation gets a fresh
identity, while a later unrelated change set and restart preserve that identity.
The initial Reaction archive stays in its original form; existing stores remain
readable. The durable configuration row uses the archived id and increments the
index under the existing Reaction root. Its authority row is absent, which the
authority projection interprets as `notification_only`.

Decision cases: first replacement, identical revalidation, changed payload,
unaffected Reaction, later unrelated add, restart, stale fingerprint,
missing object, unsupported guard replacement and malformed payload. The tests
exercise the index boundary 0→1→2→3,
and preservation of the second Reaction's authority. The pointer fuzz checks
the complete edit identity on every typed staging failure. Compound conditions
are covered by the stale/missing/valid cases, and by replaced/unreplaced job
selection. The HA swap and SQLite insert have focused behavioral tests.

CA4-180/S5 remains uncovered: proposal/adoption UI belongs to a later slice.

C-08, one `mutmut run` on `cancel_reactions`, `append_reaction_successors` and
`restage_routine_reactions`: 466 mutants, 384 killed, 52 message-only survivors,
30 others. Of the 30, 21 are typed staging checks excluded by C-08 and covered
by the full-tuple table (extended for the new archive fields); one is an old
line outside this slice; two change runtime-no-op `cast` types; two only change
the opaque generation-id prefix. The remaining four exposed a redundant kind
check and three unreachable `zip(strict=True)` guards, removed after triage.
No second mutation run was made, per C-08.
