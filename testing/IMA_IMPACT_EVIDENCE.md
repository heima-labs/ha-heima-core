# IMa — composed impact index and confirmation

Layer 0 §4.7 and Layer 5 §4.2. The preview indexes active Layer-4 exact and upstream
bindings and active Layer-5 guard-profile, Reaction trigger, guard and Actuator-channel
uses against candidate declarations. The Reaction index reads `RoutinePlan` keys and
members, staged guard-profile bindings, and calls the Layer-5 member validator for
channel validity. Directly edited Reactions are excluded. Lost or invalid bindings
are `breaking`; valid bindings with changed execution meaning are `semantic_only`.
Causes are sorted before the canonical impact fingerprint. The reviewed record is
written atomically with its manifest and checked on read. Legacy manifests without
an impact row restage only with the canonical empty fingerprint. Descriptor labels
load once at the HA adapter.

Behavioral coverage: unchanged source gives no entry; missing trigger, guard, channel,
Actuator, Room match or hold is breaking; changed sensor or Actuator execution with
valid binding is semantic only. Two Reactions and multiple causes exercise aggregation;
Hypothesis checks direct-edit subsets. Combined Layer-2 and Layer-5 edits retain
invalidated active definitions and guard profiles while validating direct additions,
removals and renames against the candidate. A two-Actuator composition tests valid and
invalid Reactions together; catalog names remain unique across both. Delayed plans
and malformed stored archives are tested. Reviewed fingerprint tests cover absent,
stale and exact values; SQL tests cover atomic absence, replay and tamper rejection.
CA4-188/S1–S6 have behavioral markers and typed-error payload fuzz for S4.

C-08 checkpoint `63dc21d2`: Reaction index 185 generated, 171 killed, 8 message-only,
1 no-op cast, 5 unselected; `_persist_impact` 24 generated, 16 killed, 8 message-only.
Continuation selected Reaction index, invalidated restaging and catalog-name validation:
522 generated, 460 killed, 62 survivors. Triage: 24 message-only; casts are runtime
no-ops; fixed casa bindings make two Location mutations equivalent; impact-only error
paths and the prevalidated delay permission cannot change classification. Explicit
name length is already checked before catalog comparison. Typed archive errors use
full-tuple tests added after the run; a removed-Room mutant fails the targeted test.
Adapter calls, record fields and the empty-archive `.get` are wiring/typed staging.

Safety boundary pending IMb: a preview with a breaking Layer-5 entry is shown and
requires confirmation, but apply rejects it before SQL until IMb can append the
authority transition, cancel jobs and emit the unavailable decision fact. No IMb
effects were started. No live HA lab run for IMa.
