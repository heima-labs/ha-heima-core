# IMa — composed impact index and confirmation

Layer 0 §4.7 and Layer 5 §4.2. The preview indexes active Layer-4 exact and upstream
bindings plus active guard-profile and direct-Reaction trigger, guard and
Actuator-channel uses against
candidate declarations. Directly edited Reactions are excluded. A lost or changed
binding is `breaking`; valid bindings with changed execution meaning are
`semantic_only`. Causes are sorted before the existing canonical impact fingerprint.
The reviewed record is written atomically with its manifest and checked on read.
Legacy manifests without an impact row restage only when their fingerprint is the
canonical empty record. Shipped descriptor labels load once at the HA adapter.

Decision table: unchanged source → no entry; missing trigger/guard/channel, moved
Actuator or absent hold → `breaking`; changed sensor or Actuator execution with a
valid binding → `semantic_only`; directly edited Reaction → no Reaction entry.
Two Reactions and zero, one or three causes exercise the aggregation boundaries.
The channel compound decision has independently changing cases for missing
Actuator, missing channel, moved Room and absent hold. Hypothesis generates all
direct-edit subsets with a deterministic seed and checks that only other consumers
remain. Reviewed fingerprint tests cover absent, stale and exact values; SQL tests
cover atomic absence, persisted replay and tamper rejection. CA4-188/S1–S6 are
marked on behavioral tests, including the full typed-error identity and payload
pointer fuzz guard for S4.

C-08: the final `reaction_consumer_impact.compare_reaction_consumer_impacts`
selection generated 185 mutants: 171 killed, 8 message-only, 1 runtime-no-op
`cast`, 5 unselected outside the decision function. A redundant branch found in
the earlier run was removed. `ConfirmedComposedGenerationWrite._persist_impact`
generated 24: 16 killed, 8 message-only; no other survivor. The edit decoder's
typed staging-error branch uses C-08's full-quadruple test instead of mutation.
Adapter calls, label loading, record fields and test registration are wiring.

Safety boundary pending IMb: a preview with a `breaking` Layer-5 entry is shown and
requires confirmation, but apply rejects it before SQL until IMb can append the
specified authority transition, cancel jobs and emit the unavailable decision fact.
A combined Layer-2 breaking edit and Layer-5 edit can still fail Layer-5 restaging
before a preview. IMa continuation must retain invalidated active definitions
while validating directly edited definitions. No IMb effects were started here.
