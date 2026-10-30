# I4 — `routine.actuation_bundle` member bound

Status: closed by planning CA4-170, commit `7d5dba97` (2026-10-30).

## Contract and gap

Layer 5 §3 (`RegisteredReactionDescriptor`) requires a positive, core-owned
`max_actuation_members` field. Layer 5 §7 says the Initial-V3
`routine.actuation_bundle` member bound is fixed by the descriptor version and
allows a finite ordered bundle, but gives no numerical value. A search of the
current planning specs at HEAD `7d087b68` found no other value for this
field. The I4 plan requires staging the first admin-direct routine Reaction
in I4b, so bootstrap registration and candidate validation need the number.

## Decision requested

What is the exact `max_actuation_members` value for Initial-V3
`routine.actuation_bundle` descriptor version `"1"`? Please record it in
Layer 5 §7 (and the descriptor table if applicable). This also fixes the
staging boundary for both direct and learner-origin bundles.

## Resolution

Layer 5 §7 fixes `routine.actuation_bundle` version `"1"` at
`max_actuation_members=8`. Staging rejects nine or more members; changing the
bound requires a new descriptor version. Arbitration treats the bundle as an
all-or-nothing unit. Independent channel groups use separate Reactions, even
when they share a trigger. Layer 3 §4.4.3 rejects an over-bound resident
episode whole; that known limitation adds no I4 behavior.
