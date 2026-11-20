# D1 microtasks (post-I7 block D1)

Terse. One slice per Codex session. Order: B2 → CA4-202 → CA4-194b. Names, not line numbers:
re-find each symbol with `rg -n` at slice start. Planning base `60b6dcfb`.
Every slice: `v3-slice-start`; `v3-slice-gates`; `v3-slice-close`; commit `-s`; no deploy.
Stop only: SIZE (more points than listed) or SPEC-GAP (case not decided by cited text).

## B2 — CA4-200 Layer-5 restage mismatch

Spec: L0 §4.7 "Restage mismatch (CA4-200)", §10.1. Review `reviews/CA4-200.md` S1–S10.

- MT1 Move. `adapters/ha/restart_composition.py::restage_first_start_composition`: keep HA
  snapshot read in adapter. Move staging + classify + commit decision to new `runtime/` module.
  Keep names `snapshot_registry_ha`, `snapshot_registry_ha_with_persons` in adapter (tests patch).
- MT2 Per-Reaction restage. `runtime/routine_reaction_staging.py::restage_routine_reactions`
  today compares whole layer, raises "Stored Layer-5 Reaction differs from current core staging".
  Per Reaction:
  - stored definition rejected by current staging (`StagingFailure`, e.g. unsupported descriptor
    version) → breaking invalidation, system manifest, warning (S7).
  - same configuration + same `guard_profile_definition_fingerprint`, different recompiled
    definition → mismatch (S2).
  - different guard-profile fingerprint → not mismatch; keep current handling.
  - semantic_only Reaction must recompile exactly too.
- MT3 Mismatch activation. Publish composition without mismatched Reactions. No write, no
  manifest. Same-bootstrap invalidations in memory only (S8). Reuse in-memory publish of
  `startup_runtime.py::commit_bootstrap_upgrade`. No second publish path. No
  `commit_bootstrap_upgrade` call in that bootstrap.
- MT4 Health. Add `stored_composition_restage_mismatch` to `contracts/runtime_health.py`
  `RuntimeErrorCause`. Wire `runtime_health.py::RuntimeHealthTracker.observe` +
  `health_projection.py` like `no_active_manifest`. Per run; no persistence. S3: next run,
  cause absent, no episode.
- MT5 Commit fence. `startup_runtime.py::commit_successor`: reject before any write while cause
  holds. Do not touch `commit_first_start`, `command_reaction_authority`,
  `command_consent_authority`.
- Diagnostic: one `_LOGGER.warning` per excluded Reaction: `reaction_id`, configuration
  generation id.
- Tests (`tests/v3/adapters/ha/test_first_start_apply.py`; helpers `_routine_change_set`,
  `_stage_routine` in `test_first_start_change_set.py`; `_seed_stored_composition`):
  S2 monkeypatch `routine_reaction_staging.validate_routine_channel_member` to add a key →
  Reaction absent, DB manifest count unchanged, cause set, warning. S3 restart without patch.
  S4 `commit_successor` raises, DB unchanged. S5 trigger edge → no AtJob, no service call.
  S7 patch registered descriptor version. S8 S2 + rejected-Sensor setup. S10 S2 + failing writes.
  Regression S2 fails on base. Keep S1, S6, S9.
- Gate: `--coverage-gate CA4-200`. mutmut (C-08): MT2 decision, MT5 check.
- Out: guard-profile code-upgrade path; retry count of `commit_bootstrap_upgrade`; panel.

## CA4-202 — guard-vetoed state_transition continuation

Spec: L5 §5.1 "Guard-vetoed continuation". Review `reviews/CA4-202.md` S1–S17.

- MT1 `runtime/routine_decision.py`:
  - `RoutineEvaluation.triggered: bool` = immediate trigger matched (edge or continuation).
  - `evaluate_routine(..., continuation: bool = False)`. Only `plan.delay_window is None`.
    continuation=True: trigger matched iff `snapshot.semantic_claims[plan.trigger_key]`
    available and value == `plan.trigger_to`; unavailable → missing; else unmatched. No pair check.
  - Update monkeypatched constructor in `tests/v3/runtime/test_active_cycle_decision_apply.py`.
- MT2 New `runtime/routine_continuation.py::RoutineContinuationOwner`. Pure, no I/O, no jobs.
  State: `(reaction_id, configuration_generation_id) -> (activation_id, signature)`.
  Methods: `open`, `get`, `update_signature`, `retire`, `retire_reactions(ids)`,
  `retain_automatic(pairs)`, `retire_channel(channel_key, plans)`.
  Restart: new owner, empty.
- MT3 `runtime/active_cycle_execution.py::_decision_phase` (immediate automatic plans only):
  - signature = guard + dark part of `_delay_signature` (value + availability of
    `plan.guard_key` claim and `plan.ambient_dark_key` fact).
  - open entry, trigger claim valid and != `to_value` → retire; no continuation.
  - open entry, trigger claim unavailable → no continuation evaluation (keep open).
  - open entry, valid == `to_value`, signature changed → `evaluate_routine(continuation=True)`
    with the stored activation id.
  - generalize `_admit_evaluation(..., delayed_action_id)` → one activation-id override param
    used by delayed path and continuation.
  - keep-open predicate, only when `evaluation.triggered`:
    `guards_unsatisfied` | (`abstained` and `missing_required_input`) |
    (`eligible`, `automatic`, admission `blocked`, codes == {`action_guard_active`}).
    True → open (mint id `sha256(canonical_json_bytes((reaction_id, snapshot_id)))` if none) or
    update signature. False and entry open → retire.
  - notification-only / consent-awaiting mode → retire.
  - unchanged signature cycles: ordinary evaluation, no admission for the open activation.
- MT4 Retire hooks:
  - `_reconcile_authority`: `retain_automatic`, same pairs as `RoutineDelayOwner`.
  - `adapters/ha/active_cycle.py` composition swap, beside `_routine_delay.cancel_reactions`:
    `retire_reactions` same id set.
  - `_on_changed_edge`, after `if consumed: return`: `edge.origin != "heima"` →
    `retire_channel((edge.actuator_id, edge.controlled_channel))` for plans with that member.
- Tests: unit `tests/v3/runtime/test_routine_continuation.py`. Scenarios via builder in
  `tests/v3/runtime/test_ambient_dark_guard.py` (`test_dark_room_entry_admits_daylight_...`,
  helpers `_dark_change_set`, `_lux_states`): S1–S7, S16, S17. Decision-phase tests in
  `test_active_cycle_decision_apply.py`: S8–S12, S15. Mark `@pytest.mark.spec("CA4-202/Sx")`.
  Exempt in commit: S13 (no `occurrence` trigger in code), S14 (no cover member / other
  admission guard in routine contract).
- Gate: plain `v3_gates.sh CA4-202` (no `--coverage-gate`: S13, S14 exempt). mutmut: owner +
  keep-open predicate.
- Out: delayed path behavior; L8 explanations; Layer 3.

## CA4-194b — editable stability of generated rules (CA4-203)

Spec: L2 §2.6.1, §2.8.1, §2.8.2; L8 §6.2 "Core-generated objects"; L8 §11 Devices.
Review `reviews/CA4-203.md` S1–S8, S11, S12 (S13 is I9); `CA4-194` S13, S14; `CA4-196` S12.

- MT1 Archive. `runtime/registry_candidate.py::RegistryDefinitions` + new field
  `generated_stability: Mapping[str, Stability]` (default empty). Layer-2 archive writes field
  only when non-empty. `storage/layer2_definition_archive.py` accepts base field set or base +
  `generated_stability`. Unchanged config restages byte-identical (CA4-200 S1 test + home copy).
- MT2 Derivation. Apply override, else default:
  `fusion_staging.py::_derive_room_occupancy` (default `Stability(to_false=Window(120))`),
  `_derive_casa_occupancy` (default `Stability(unavailable_grace=Window(300))`),
  `person_producers.py` presence.household (default `Stability(Window(120), Window(600),
  Window(300))`). Override for id not generated this staging → dropped from candidate archive.
  Staged candidate exposes `generated_ids: frozenset[str]` (generic; no id-prefix checks
  outside derivation).
- MT3 Edit. `runtime/successor_change_set.py`, `object_kind == "fusion_rule"`, id in active
  `generated_ids`:
  - `add` → `conflict` `/fusion_id`. `remove` → `conflict`, field None.
  - `replace`: fingerprint vs `object_definition_fingerprint` of active generated rule; decode
    payload; compare `encode_layer2_definition` field by field except `stability`; first diff →
    `unsupported` at `/<field>`; else store stability (equal to default → delete key).
    Diff entry via `object_diff`.
- MT4 Query field (L8 §6.2, §13; CA4-203 S12). `adapters/ha/object_websocket.py::_objects`:
  every item gets `editable_fields`. `fusion_rule` with id in active `generated_ids` (MT2, reach
  it from `active`) → `["/stability"]`; everything else → `None`. Reactions → `None` (no
  learner-origin Reaction in code; CA4-201 pointer
  `/canonical_descriptor_configuration/guard_profile_id` belongs to I9). `objects/get` reuses
  `_objects`, so both carry it. No id-prefix or `object_kind` check in the adapter.
- MT5 Panel (`frontend/src`). `forms.js::isReadonlyField(path, currentKind, editableFields)`:
  `editableFields` array and path not equal to / under any entry → read-only. Pass
  `this._draft.current?.editable_fields` from `panel.js::_renderField`. Same check hides array
  add/remove buttons and disables union `kind` selects on read-only paths. Save unchanged:
  `savedEdit(current, 'replace', payload)` with the full definition (`savedPayload` →
  `unwrap`). Remove button unchanged: staging answers `conflict`, shown by existing error path.
  No reset button (default = `replace` with default value). Tests: `frontend/test/forms.test.js`
  (keep existing `isReadonlyField` asserts), `tests/v3/adapters/ha` websocket test for S12.
- Tests: S1 120→15 s; S2 add Sensor keeps 15 s; S3 change weight → `unsupported`; S4 add/remove →
  `conflict`; S5 stale fingerprint → rebase; S6 restore default deletes key; S7 last Sensor
  removed → override gone; S8 casa; S11 restart reads stored value. Archive regression: home
  copy restart identical.
- Gate: `v3_gates.sh CA4-203 CA4-194 CA4-196` (no coverage gate: S9, S10 need Layer 3).
- Out: derived learning instances (I9); forms/schema (D2).
