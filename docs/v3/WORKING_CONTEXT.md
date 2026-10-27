# V3 implementation working context

Current state only. This file is **overwritten**, not appended: keep it under ~200 lines.
Per-slice detail belongs in its evidence record (`testing/` at the repository root for
recent C1 work, `docs/v3/testing/` for earlier blocks). Approved implementation decisions
live in `IMPLEMENTATION_DECISIONS.md`; CA4 alignment status in `CA4_RECONCILIATION.md`;
phase plan and acceptance criteria in `DEVELOPMENT_PLAN.md`. The full history up to
2026-10-27 is in `archive/WORKING_CONTEXT_2026-10-13_to_2026-10-27.md` — read it only to
answer a specific historical question, never as bootstrap.

## How to update (end of every slice, before yielding on unfinished work)

1. Rewrite "Verified state" and "Current slice" in place; do not add a new dated section.
2. Move a finished slice to one line in "Recently completed" (drop the oldest beyond 10;
   Git and evidence records keep the detail).
3. A developer-approved implementation decision goes to `IMPLEMENTATION_DECISIONS.md`;
   a question awaiting the developer goes under "Open decisions".
4. Never claim a test ran when it did not; say "not run".

## Verified state — 2026-10-27

- Implementation: branch `feat/v3-implementation`, last code commit `83c3773b`
  ("Compose semantic ports and multi-instant actuator cycle batch"), followed by one
  documentation-only commit that restructured these handoff files.
  Last recorded full gate at that commit: 4,513 V3 tests passed (seed 3145), Ruff,
  mypy on 246 sources and `git diff --check` passed. No live HA test in recent blocks.
- Planning (read only): `../ha-heima-component-v3-planning`, branch `feat/v3-planning`,
  HEAD `eeeac8e5` (CA4-161). Implementation is reconciled through CA4-160 (`e1fc0acc`);
  **CA4-161 (semantic resolver fingerprints and kind versions) is not yet reconciled.**
- Plan position (`DEVELOPMENT_PLAN.md`):
  - A1: mechanism in place; final acceptance waits for C3/D1 (complete producer inventory).
  - A2: complete to Layer 0 spec (2026-10-20). A3: mechanism closed (2026-10-21).
  - A4: mechanisms complete in isolation (2026-10-23, `testing/A4_MECHANISM_CLOSURE.md`).
  - B1: real HA Sensor/calendar ingress verified in the isolated lab; not yet bound to an
    active generation.
  - **C1 in progress**: Layer-2 registry generation, impact/fingerprints, archive restage
    and Layer-4 static semantic staging are built; composed generation activation is not.
  - C2, C3, D1, D2: not started.

## Current slice — interrupted (Codex quota), uncommitted

Two uncommitted blocks are in the worktree. Verify each before committing; do not
assume they are complete.

1. **Frozen-history multi-instant barrier** (Layer 0 §3.5/§4.1). Capture and frozen-view
   validation now accept same-cycle interior instants up to the barrier.
   Files: `runtime/frozen_history_capture.py`, `runtime/frozen_history_view.py`, their
   tests, `tests/v3/mutation_frozen_history_multi_instant.py`.
   Evidence: `testing/C1_FROZEN_HISTORY_MULTI_INSTANT.md` — focused 23 passed, 3 mutants
   killed; **full suite result pending**; repo-wide mypy reported 3 errors in the
   concurrently edited semantic modules below.
2. **Composed semantic state generation + semantic input consumer impact** (Layer 4 /
   Layer 0 §4.7). Files: new `runtime/composed_semantic_state_generation.py`,
   `runtime/semantic_input_consumer_impact.py`, edits to
   `runtime/semantic_static_candidate.py`, `runtime/semantic_state_generation_staging.py`,
   their tests and `tests/v3/mutation_composed_semantic_state_generation.py`.
   **No evidence record yet; status unknown.** Check it against CA4-161 before finishing,
   since CA4-161 defines the resolver fingerprints this composition needs.

## Next action

1. Run the full V3 gate on the worktree; fix the mypy errors; finish/verify block 1 and
   commit it alone.
2. Reconcile CA4-161 (planning `eeeac8e5`): add its row to `CA4_RECONCILIATION.md`,
   then finish block 2 against it (per-resolver fingerprints, kind versions) and commit.
3. Then, per the last recorded plan: composed semantic generation activation; finish
   authenticated manual-event pairing at the cycle owner; sweep the remaining
   same-instant assumptions (overflow, frozen history, coverage) for Layer 0 §3.5.

## Known open work and limitations (not decisions)

- Trusted HA freshness proof and exhaustive gap reporters (process interruption,
  source age, queue overflow) are not wired; hot history cannot be certified complete.
- Layer-3–7 validated consumer-binding exports do not exist yet
  (`testing/C1_CONSUMER_BINDING_READINESS.md`).
- Calendar archive code-upgrade invalidation still needs composed bootstrap staging
  and diagnostic ownership (CA4-157/158).
- `NoOutcome` in `SampleBinding` awaits the registered learning-family validator.
- Opening effective-name collisions with composed locale fallback names need a
  renderer/locale source before the check is complete.
- Mass eviction latency: accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04).
- Two pre-existing Fusion files have format drift; focused format checks exclude them.
- CT-4 release gate: automatic comfort-trajectory action needs frozen numerical
  calibration and reproducible evidence before release (phase D).

## Open decisions

No question is pending with the developer as of 2026-10-27. Earlier questions (numeric Formula
claim/unit context, structured core claims, Formula self-memory, empty Calendar
classifier, core household signatures, event-source ownership, multi-source cooking
identity) were resolved by planning CA4-153–160.

## Recently completed (newest first)

- `83c3773b` consumer impact wrapper, semantic Layer-4 ports, Actuator cycle pairing;
  fixed `InFlightEvictionOwner` last-fact barrier check.
- `b9b16dfb` CA4-160 cooking heat-source namespace; semantic static candidate.
- `64197515` four initial Layer-4 activity definition shapes.
- Ordered multi-instant cycle admission (`testing/C1_MULTI_INSTANT_CYCLE.md`).
- Exact Layer-2 contracts for semantic staging
  (`testing/C1_LAYER2_SEMANTIC_CONTRACT_INVENTORY.md`).
- Clock-gap intents in hot continuity (`testing/C1_CLOCK_GAP_HOT_CONTINUITY.md`).
- Pure Actuator channel-state projection
  (`testing/C1_ACTUATOR_CHANNEL_STATE_PROJECTION.md`).
- Cycle-bound intake and history bridge (`testing/C1_CYCLE_INTAKE_BRIDGE.md`).
- Room occupancy definition staging (`testing/C1_LAYER4_ROOM_OCCUPANCY_STAGING.md`).
- Exact Actuator channel-state claims (`testing/C1_ACTUATOR_CHANNEL_STATE_CLAIMS.md`).
