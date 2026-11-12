# I6g-r — Claude review of `ca42d080` (2026-11-12)

Scope: `docs/v3/DEVELOPMENT_PLAN.md` item I6g-r (1)–(5) and CA4-191. Planning HEAD `8b41451b`,
implementation HEAD `ca42d080`. Read-only review; no code changed.

## Spec basis

- Layer 5 §4.2: a removed Reaction or guard profile keeps its root; re-add appends an immutable
  successor generation; a restored Reaction is `notification_only` with no inherited authority or
  consent.
- Layer 8 §6.2–6.4: preview and apply are exact; a blocking staging error binds to the edited
  object.
- CA4-191: a Layer-5 staging contribution reports only `StagingError`s through `validate_edit`
  and preview; CA4-180/S5 withdrawn.

## Gates re-run at `ca42d080`

`bash scripts/v3_gates.sh CA4-191`: pytest 5,412 passed; Ruff format and check, mypy (317 files),
economy, diff check passed. Spec coverage (INFO): CA4-191 S1–S5 uncovered. `npm test`: 28 passed.

## Findings

### F1 — High — second remove/re-add of an unchanged Reaction fails apply (CONFIRMED)

- `custom_components/heima/v3/runtime/routine_reaction_staging.py:524` (`_successor_reaction_generation_id`),
  used at lines 562 and 723; insert at `custom_components/heima/v3/storage/sqlite_reaction_governance.py:212`.
- The successor `configuration_generation_id` hashes `(reaction_id, stored Layer-5 generation id,
  configuration, plan_fingerprint)`. After a removal the Reaction is absent from the Layer-5
  archive, so the stored Layer-5 generation id can repeat: it is the constant empty-owner id when
  no Layer-5 object remains, and the same content id when the rest of Layer 5 is unchanged.
  The prior configuration generation of the Reaction is not an input.
- Rule: Layer 5 §4.2 (append-only, immutable generations per retained root); Layer 8 §6.4
  (preview and apply are exact).
- Failure: add `living_lights` → remove → re-add (generation 1) → remove → re-add with the same
  configuration. Preview passes; apply raises `sqlite3.IntegrityError: UNIQUE constraint failed:
  reaction_configurations_v1.configuration_generation_id`, surfaced as
  `RuntimeError: V3 successor composed generation commit failed`. Reproduced with a temporary
  probe that reuses the helpers of `tests/v3/runtime/test_successor_change_set.py`, for both the
  guard-profile-kept and guard-profile-removed variants. The probe is not in the repository.
- If the insert were not unique-keyed, the re-added generation would carry the earlier
  generation's id, and authority or consent bound to that id could be inherited.
- Precedent in the same commit: `append_guard_profile_successors`
  (`sqlite_reaction_governance.py:228`) hashes the previous durable generation id, which is unique.

### F2 — Low — the re-add test copies the production id formula (CONFIRMED)

- `tests/v3/runtime/test_successor_change_set.py`, `test_removed_reaction_readd_appends_generation_without_authority`.
- The test recomputes the expected id with the same hash inputs as production, so it asserts the
  formula, not the uniqueness contract. Rule: `AGENTS.md` principle 9 (no production logic in
  test oracles). F1 passed this test.

### F3 — Low — CA4-191 scenarios have no spec markers (PLAUSIBLE)

- `docs/v3/CA4_RECONCILIATION.md` row CA4-191 says "No implementation slice", and the gate
  reports S1–S5 uncovered. S1 (`unknown_reference` at `/guard_profile_id`) and S3 (rename with a
  stale `expected_fingerprint`) exercise existing behavior. Missing check: whether existing tests
  cover them without markers.

## Checked without findings

Guard-profile successor generations (append, index, actor/time); re-added Reaction authority and
consent reset (`notification_only`, no grant); every runtime caller of
`stage_change_set_preview` passes `retained_roots` where edits exist (restart and first start have
no Layer-5 roots to retain); binding of stored-Reaction errors to the guard-profile edit; guard
drift comparison excluding replaced or removed profiles; inspector shows the unwrapped saved
definition with empty and `null` values. No public HA command or persisted schema changed.

## Verdict

Items (2)–(5) match the spec. Item (1) is incomplete: F1 blocks repeated remove/re-add.
