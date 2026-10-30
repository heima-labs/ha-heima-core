# I4 — `routine.actuation_bundle` member bound

Status: awaiting planning decision (2026-10-30). No I4b runtime code has been written.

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

I4's lab scenario uses one light, but setting the descriptor maximum to one
would choose a general product limit from a single example. No placeholder or
implementation-only maximum will be registered before the planning decision.
