# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `0cf9ac07`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-04

- Branch `feat/v3-implementation`. I1–I3 and I4a–I4i accepted in the isolated HA
  V3 lab; I5a–I5c and I6a accepted. I4h covers the two-Reaction lab house.
- R1 and R2 typed staging failures complete. R2b is `96a174b6`; see
  `testing/R2B_STAGING_ERROR_EVIDENCE.md`. Full V3 at R2b: 5,187 passed.
  C-08 (commit `28d1bb6a`) replaces typed-error mutmut with full-quadruple
  table checks and fuzz guards; do not restart mutmut for those errors.
- Current worktree had only unrelated untracked `docs/assets/heima-avatar-kit/`
  before I6b-2. Preserve it. Planning HEAD was unchanged and clean.

## Current slice — LSa-3 stopped at scheduler-owner preflight (2026-11-05)

The requested stop condition applies before implementation: the shared
`AtJobScheduler` can hold `layer5.pending_apply` jobs for a superseded or removed
Reaction configuration. `RoutineApplyStep` carries `reaction_id` and
`configuration_generation_id`; `active_cycle_execution.py` registers its
`apply_step_id` as a physical-confirmation job. The LSa-2 swap does not cancel
these jobs. `_reconcile_authority` cancels them later during a cycle, which does
not establish cancellation at the swap boundary. Scheduler owners found in
the active cycle: `layer0.continuity`, `layer0.divergence_hold`,
`layer2.fusion`, `layer5.delayed_action`, `layer5.pending_apply`.
The pending-apply owner is outside the four authorized LSa-3 intervention
points. No runtime or test changes were made; C-08 mutmut was not run.
Full gates: 5,271 passed, Ruff format/check, mypy (309), economy and diff
check passed. No CA4 scenario ID applies.
Planning HEAD `0cf9ac07` is unchanged and clean; unrelated untracked avatar
kit remains untouched. Next: decide how pending-apply jobs and their callbacks
are retired atomically for a superseded or removed Reaction generation, then
rescope LSa-3 in a fresh session. Production still recreates the cycle owner.

Spec digest (LSa): Layer 0 §4.7 swaps all layer pointers at a cycle boundary;
Layer 5 §4.2 cancels predecessor and removed Reaction future jobs at commit,
while unchanged configuration generation jobs remain. Layer 2 §9 rejects
superseded Fusion dwell/grace callbacks. Layer 0 §4.8 atomically re-declares
committed-state subscriptions at the swap. Layer 2 §2.5 retains unchanged
producer state in LSb. D-LS-1/2/3 govern holder reconfiguration.

## Previous slice — LSa-1 done (2026-11-05)

The five Layer-0 holders now have `reconfigure` methods for staged composition swaps.
The retry queue retains old loss bindings; state and event buffers keep unchanged
history, horizons and append clocks; continuity keeps process observation, unchanged
trust and every gap boundary, including removed-stream boundaries; the hold manager
keeps live expiry and rejects removing a held channel. Tests cover added, removed
and unchanged entries, including lifetime uniqueness of removed-stream boundary IDs.
LSa-2 calls these methods at the cycle boundary. No other production function changed.
Focused tests: 146 passed. Full V3: 5,267 passed. Ruff format/check, source mypy
(309), economy (683 guards against baseline 688), and diff checks passed.
One mutmut run on the five new methods (no new helpers): 81 generated, 67 killed,
14 message-only survivors, no other survivors.
CA4-185 coverage: S5 uncovered, unrelated to this slice; no scenario with an ID
applies. Planning HEAD `0cf9ac07` stayed clean; unrelated untracked avatar kit
untouched. Claude fix `539f3849`: reconfigured buffers take the newly declared horizon
(D-LS-3). Developer decision (2026-11-05): the `on_active_composition` hook moves from LSa-2
to LSa-3, because a port bound to the old generation raises `InactiveProducerGeneration`;
until LSa-3 the owner is still recreated at each commit (temporary). Next: **LSa-2** (4
points, tested on the owner, not hooked) in a fresh session.

Spec digest (LSa): Layer 0 §4.4 retains a stream-gap boundary until no supported
read can require it; §4.7 activates all layer pointers at the next cycle boundary.
Layer 5 §4.2 cancels predecessor-generation future jobs while unchanged Reaction
jobs persist; Layer 2 §2.5 preserves unchanged producer state in LSb. D-LS-1,
D-LS-2 and D-LS-3 govern the five holder swaps. No CA4 scenario with an ID applies.

## Previous slice — S2a done (2026-11-04)

Successor Layer-5 `add` now stages saved Reaction and guard-profile definitions with
new edits in one generation, preserving each saved definition byte for byte. Governance
inserts generation zero only for added ids in the composed-generation transaction.
The three websocket paths and `commit_successor` pass both saved archive and additions;
the active composition listener refreshes the Reaction catalog. Focused tests 64/64,
full V3 5,255/5,255; Ruff format/check, mypy (309), economy and diff checks passed.
CA4-180 coverage cites S2; S5 remains for proposal work (I9). One mutmut run on
decoder, restage, preview, commit and governance: 1,236 selected, 1,060 killed,
102 message-only and 74 other survivors. Changed-line decision survivors were
resolved by targeted tests and manual mutant checks; remaining changed-line
survivors are typed-error mutations (C-08), runtime-no-op `cast` changes or a
no-op empty governance hook. No spec question.
Planning HEAD `0cf9ac07` is clean; unrelated untracked avatar kit remains untouched.
Next: **LSa** in a fresh session (approved 2026-11-05). Found by Claude: every successor commit
closes the HA cycle owner (`scheduler.cancel_all()`) and builds a new one, losing every job and the
in-memory cycle state, against Layer 0 §4.7, Layer 5 §4.2 and Layer 2 §2.5. LSa (pointer swap at
the cycle boundary, job retention per Reaction generation) and LSb (producer state carried by
semantic fingerprint) precede S2b-1. S2b was split by the
developer on 2026-11-04 into S2b-1, S2b-2 (rename) and S2b-3 (removal effects; reused by IMb).

Spec digest (S2a): Layer 5 §4.2 gives every added Reaction generation zero and
`notification_only`; Layer 8 §6.2 requires exact-base successor adds with a null
expected fingerprint. Stored Layer-5 definitions must restage byte-identically.
CA4-180/S2 covers an absent guard profile in a later add; CA4-180/S5 concerns proposals (I9).

## Previous slice — S1c done (2026-11-04)

Person replace/remove now decode after exact base and fingerprint checks. A Person in
`HouseholdConsentAuthority` cannot be removed, reclassified, or have `ha_user_id` cleared;
changing that ID to another non-null value remains allowed. All three successor websocket
paths pass the authority projection. `commit_successor` rechecks the active and proposed
Person registries under `_composition_lock`, and governance updates that projection under the
same lock. CA4-136/S1, S4 and S5 have focused tests; S2 is existing command 7, while S3's
dependent impact entries await IMa. Planning `0cf9ac07` only changed the CA4-136 review
since the prior context. Next: **S2a** in a fresh session.

Spec digest (S1c): Layer 2 §2.8 and §9 reject removal or reclassification of a Person
still in consent authority; Layer 5 §7.1.1 removes authority immediately via command 7.
D-S1-1 fixes `conflict`, field paths and `reference_kind`. Layer 8 §6.2 supplies the
successor edit and exact-base contract. CA4-136/S3 needs the later impact index (IMa).
Changed: successor decoder, startup runtime, three websocket adapters, four test modules,
and this context. Focused successor tests 57/57; full V3 5,248/5,248; Ruff format/check,
mypy (309), economy and diff checks passed. CA4-136 coverage cites S1/S4/S5; S2/S3
remain informational gaps for the reasons above. Mutmut on decoder and commit: 482 selected,
438 killed, 34 message-only and 10 other survivors; changed-line survivors are two
unreachable add-condition variants and two runtime-no-op `cast` variants. No spec question.

## Previous slice — S1b done (2026-11-04)

S1b adds Sensor, Fusion and Actuator replace and Actuator remove; Person replace/remove stay
`unsupported` until S1c. Replace reuses the first-start decoders with the payload id check, base
existence and exact expected fingerprint. A Layer-2 dependent rejects the candidate bound to the
dependent (Layer 2 §2.5; Sensor removal under a Fusion gives `unknown_reference`
`/inputs/0/fact_type` with `reference_kind=state_producer`); a Layer-5 Reaction using an Actuator
stays rejected by the unbound restage failure until IMa/IMb. Codex wrote the change; Claude
finished it (formatting with `ruff-v3.toml`, gates, mutation). Known pre-existing inconsistency:
a null payload gives `required` from the Actuator decoder and `invalid_type` from Sensor/Fusion.
Next: **S1c** (Person replace/remove with the D-S1-1 consent-authority rejection).

## Previous slice — S1a done (2026-11-04)

Successor `add` decodes Room, Sensor, Fusion, Actuator and Person with the first-start
decoders. It rejects non-null expected fingerprints, mismatched payload ids, ids already
in the base and invalid payloads with typed errors bound to the edit. Actuator and Person
inventories enter the complete candidate. Add changes use `old=None`; ObjectDiff remains I6c.
The offline §11 sequence commits rooms, then devices, then Person against each updated base.

Measured eight intervention points: operation dispatch, add fingerprint, payload id,
base duplicate, Actuator inventory, Person inventory, add changes and add tests/offline
sequence. No decoder, impact rule or `commit_successor` change was needed. Changed:
`runtime/successor_change_set.py`, `test_successor_change_set.py`,
`test_r1d_error_contract.py`, and this context. Focused tests 37/37; full V3
5,227/5,227; Ruff, mypy (309), economy and diff checks passed. Spec coverage
informational with CA4-167 S4/S6/S7 and CA4-180 S1 cited. Mutmut: 45 selected decision mutants,
40 killed; five dispatch survivors were resolved with a new operation table and all
five were manually verified to fail. Planning HEAD `5daf408d` is clean; unrelated
untracked `docs/assets/heima-avatar-kit/` remains untouched. No spec question.
Next action: S1b in a fresh session, per the approved order below. Developer decisions
(2026-11-04): S1b is 4 pairs (Sensor/Fusion/Actuator replace, Actuator remove); Person
replace/remove move to S1c with the CA4-136 consent-authority rejection (D-S1-1); the impact
index IMa/IMb follows S2b (`DEVELOPMENT_PLAN.md` §I6).

Spec digest (S1): Layer 8 §6.2 requires `add`/`replace`/`remove`,
one edit per object in canonical order and an RFC-8785 definition fingerprint
from the base generation (`None` for add). §6.4 and Layer 0 §4.7 compare the
active base even for empty impact. Layer 8 §11 applies each first-start step
as an ordinary change set. CA4-180/S4 requires a typed out-of-range Fusion
stability error; §I6 allocates replace/remove to S1b.

## Previous slice — I6b-2 complete (2026-11-04)

Seven D-I6-4 kinds have admin lists and first-start add forms in the Lit panel.
The forms build full payloads, keep edits in the browser session and call
`change_set/validate_edit`; the inspector places each typed error at its
`field_path`, including nested fields, or at the form top. Reaction metadata
comes from `reactions/descriptors`. Existing object addresses resolve through
`objects/get`; the inspector shows identity. S1/S2 will make successor edits
valid and expose editable existing definitions; I6c adds preview/apply and
exit warning. See `testing/I6B2_FORMS_EVIDENCE.md` for scope and gates.

Spec digest (I6b-2):
- Layer 8 §5.1: stable section/type/id addresses; absent or forbidden object gets one notice.
- Layer 8 §6.2 (`L8-CHANGE-SET`, depends on L0 §4.7): browser-session change set,
  canonical edit order, one edit per object. RFC8785 fingerprint is needed by S1.
- Each edit is validated immediately; error points to a payload field, null to form top.
- Layer 8 §12: en/it resources, English fallback, `staging_error.<code>` with params.
- Layer 8 §13: admin `objects/list|get` with generation; `reactions/descriptors`
  supplies admin-direct descriptor fields; panel holds no duplicate descriptor.
- D-I6-2/4: Node tests for pure mapping; forms only Room, Sensor, Actuator, Fusion,
  Person, routine Reaction and guard profile. I6c owns preview/apply UI.

Changed: `frontend/src/{panel,forms}.js`, `frontend/test/forms.test.js`, en/it
resources, built bundle, this context and I6b-2 evidence. Node 12/12, Python
5,187/5,187, Ruff, mypy (309), economy and diff checks passed. Isolated lab
I6a panel acceptance passed: panels to both roles, bundle HTTP 200 and first-start
session; no interactive browser form test. No specification question.

**I6b-2r (Claude, 2026-11-04):** errors whose `field_path` has no rendered field now show at
the form top (they were dropped and blocked staging silently); a Reaction draft carries its own
descriptor (was always `descriptors[0]`). Open: interactive browser rendering of the forms has
never run; the panel hard-codes guard-profile bindings, the Routine trigger and Actuator channel
defaults because `reactions/descriptors` (CA4-182) does not carry them — spec gap awaiting the
developer.

**Spec coverage (CA4-185, from S1):** cite the slice's CA4 scenarios with
`@pytest.mark.spec("CA4-<n>/S<k>")` and run `--coverage` (AGENTS.md gates); add an `ID` column to a
touched CA4 table only through a planning commit by Claude. Informational for S1 and S2.

**Approved order:**
S1a → S1b → S1c → S2a → LSa-1 → LSa-2 → LSa-3 → LSb → S2b-1 → S2b-2 → S2b-3 → IMa → IMb → S3 → I6c → I6d → I6e → CF → I7.

## Relevant decisions and limits

- `DEVELOPMENT_PLAN.md` §I6 and `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the
  frontend toolchain, tests, command limits, form scope and layout.
- S1 adds `add`/`replace`/`remove` after first start for Room, Sensor, Fusion,
  Actuator and Person with expected fingerprints. S2a/S2b do the same for Layer 5;
  S3 tests the guided sequence over websocket. This is an implementation gap,
  already sized and approved 2026-11-04, not a new specification question.
- I6c owns the change-set bar, preview, apply, rebase and exit warning. I6d
  owns first-start guidance, promotion and consent. CF creates the integration
  before I7. No V2 migration.
- Developer approved automatic signed-off commits after each verified block.
  Do not push, merge, publish or deploy by implication. Preserve the untracked
  avatar kit. Do not modify `AGENTS.md` or the Mutation rule for C-08; Claude owns them.
- Remaining Layer-3–7 consumers, calendar diagnostics, the Layer-5 descriptor
  catalog beyond the routine and CT-4 release gate remain later work.
