# I6g-r2 — successor Reaction generation ids (2026-11-14)

Scope: `docs/v3/DEVELOPMENT_PLAN.md` item I6g-r2 (1)–(8), decision D-I6-6, findings F1–F3 of
`testing/I6GR_CLAUDE_REVIEW.md`. Planning HEAD `8b41451b`. Implementation base `4874722b`.
Implemented by Claude while Codex was unavailable.

## Change

- `read_retained_reaction_roots` maps each Reaction root to its durable head
  `configuration_generation_id` (read through `read_reaction_identity`).
- `_successor_reaction_generation_id` hashes `(reaction_id, prior durable generation id,
  configuration, plan_fingerprint)`. Re-add and `replace` both use it; the stored Layer-5
  generation id is no longer an input (F1).
- `stage_change_set_preview` passes `retained_roots.reactions` to both restage paths.
  Generation 0 is unchanged. No persisted schema or public command changed.

## Plan items

| Item | Evidence |
| --- | --- |
| (1) D-I6-6 for re-add and `replace` | `routine_reaction_staging.py`, `sqlite_reaction_governance.py` |
| (2) two remove/re-add cycles, indices 0/1/2, distinct ids, apply succeeds | `test_removed_reaction_readd_appends_generation_without_authority` (3 variants: plain, promoted, guard profile removed). Probe with the prior id forced to a constant, `-k "readd or alternating"`: 4 failed with `IntegrityError` on `configuration_generation_id` (as in F1), 1 passed. |
| (3) promotion after the first re-add → second re-add is `notification_only`, no authority or consent | same test, `promote=True` promotes the head before each cycle |
| (4) `replace` X→Y→X→Y: contiguous indices, distinct ids | `test_alternating_reaction_replace_appends_distinct_generations` |
| (5) restart after re-add and after `replace` reproduces the stored archive | restart section of both tests above |
| (6) no test recomputes the id formula (F2) | formula assertion removed; tests assert uniqueness, index contiguity, prefix and archive/durable agreement. Pure in-memory tests use opaque prior ids (`_in_memory_roots`). |
| (7) CA4-191 markers (F3) | S1: `test_successor_reaction_replace_error_quadruples`, `test_successor_layer5_add_error_quadruples`; S3: `test_reaction_rename_stale_fingerprint_conflicts`; S5: `test_exact_generation_and_head_preconditions_independently_reject`, `test_any_other_generation_cannot_authorize`. S2 uncovered: the comfort-trajectory descriptor is not implemented. S4 uncovered: proposal acceptance is not implemented. |
| (8) gates and C-08 | below |

## Gates

`bash scripts/v3_gates.sh CA4-191`: pytest 5,413 passed; Ruff format/check, mypy (317 files),
economy, diff check passed; spec coverage CA4-191 uncovered S2, S4. `npm test`: 28 passed.

## C-08 (one mutmut run)

Selected: `x__successor_reaction_generation_id*`, `x_read_retained_reaction_roots*`,
`x_restage_routine_reactions__*`.

- `read_retained_reaction_roots`: 20 killed, 8 survived, all message-only.
- `_successor_reaction_generation_id`: 17 killed, 13 survived. `cast(None, …)`: equivalent
  (runtime no-op). Six survivors on the `StagingFailure` for a missing prior id: the branch is
  unreachable (every caller passes durable roots), so it was removed per C-08 (direct index).
  Two survivors on the `"reaction-config-"` prefix: killed by new prefix assertions in both
  tests (prefix only; the formula is not recomputed). Four message-only.
- `restage_routine_reactions`: 605 killed, 65 survived (49 message-only), 179 not checked.
  All 21 mutants that touch the changed lines were killed; remaining survivors are on unchanged
  lines.
- `restage_routine_reactions_with_invalidated` and `stage_change_set_preview` changes are
  argument plumbing (C-05).
