# AD ambient_dark guard evidence (CA4-192)

- Scope: Layer 5 §3.2 `ambient_dark` v1 (optional in `routine.actuation_bundle.guards.v1`), the
  optional-binding veto rule (D1), Layer 2 §3.3/§3.6/§5.3 inputs, Devices admin shapes for an `lx`
  Sensor and a `numeric.hysteresis_condition.v1` Fusion, guard-profile binding from the panel.
  Decisions D-AD-1..3 in `docs/v3/IMPLEMENTATION_DECISIONS.md`.
- Code: `runtime/reaction_guard_capabilities.py` (staging validator, pure evaluator);
  `routine_reaction_staging.py` (canonical binding list replaces the fixed occupancy binding);
  `routine_decision.py` (`RoutinePlan.ambient_dark_key`, `failed_action_guards`);
  `active_cycle_execution.py` (admission veto, decision record, delay signature);
  `reaction_consumer_impact.py` (breaking/semantic impact); `change_set_staging.py` (numeric
  Sensor, hysteresis Fusion); `core_formula_bootstrap.py` (initial core units);
  `registry_candidate.py` (solar Sensors for a hysteresis over solar facts, L2 §3.6);
  `restart_composition.py`, `sensor_unit_snapshot.py`, `successor_change_set.py` (quantitative
  Sensor decode at restart/successor); panel `forms.js`/`panel.js`, locales, rebuilt bundle.
- Tests: `tests/v3/runtime/test_ambient_dark_guard.py` (31) covers S1–S9, S11, S12, canonical
  binding list, Zone membership MC/DC (contains / exists-not-containing / unknown), restart restage, successor impact (semantic and breaking/invalidated), and the
  S11 governance path (guard replace adopted by a Reaction replace → generation 1,
  `notification_only`). Node: 34 passed (new CA4-192 forms test).
- S10 (shading Reaction with an optional `quiet_hours.v1` binding) is not covered: neither the
  `environment.solar_shading` descriptor nor `quiet_hours.v1` exists in V3 code. The D1 mechanism
  it checks (a permitted extra binding vetoes) is exercised by `ambient_dark` (S2, S3).
- S6 is covered at staging/evaluator level with the shared solar candidate. The live HA path for
  the core Sun Sensors is not wired: change-set snapshots do not capture the observer location and
  `adapters/ha/solar_pair_admission.py` has no production importer (pre-existing; it also blocks
  `environment.solar_incidence.v1` in the admin path). Open item, not in the AD plan.
- Isolated HA V3 lab (18823, `tests/v3/live_ha/ad_ambient_dark_acceptance.py`, 2026-11-15):
  fresh database; template `sensor.heima_v3_lux` (`lx`) from an `input_number`; one change set
  with the lux Sensor, the `below` hysteresis (20/40 lx), the guard profile with `ambient_dark`
  and the entry routine; promotion and consent to `automatic`. Result:
  `s2_daylight_light_on=false`, `s3_unavailable_light_on=false`, `s1_dark_light_on=true`,
  `s4_light_still_on=true` (lux raised to 400 after admission); decision records: 2 blocked with
  `action_guard_active` / `["ambient_dark"]`, 1 admitted. Config restored byte for byte,
  temporary credentials revoked. No action on the home installation.
- Economy: guard ratchet 688 → 691. The three remaining exact-type checks are admin-payload
  trust-boundary discriminators (numeric Sensor shape, hysteresis Fusion shape, guard binding
  list items); redundant internal checks were removed (P-12).
- Techniques (P-14, decision/safety logic): decision table and MC/DC for the evaluator
  (absent, unavailable, `False`, non-boolean, `True`) and the Location rule (subject Room, casa,
  Zone branch, other Room); boundaries via the lab (5/300/400 lx against 20/40). Property-based:
  the existing payload-pointer fuzz guard covers the routine edit; no new generated property.
  Staging rejections are typed staging errors (C-08: table-checked, not mutated).
- mutmut (C-08, changed decision functions `ambient_dark_passes`, `ambient_dark_key`,
  `failed_action_guards`): 31 generated, 27 killed, 0 message-only, 4 survivors equivalent
  (`cast(None, …)` no-op; the trusted-archive decode path label used only in the error message).
  The stale `mutants/` copy was synced (CF `config_flow.py`, translations) before the run.
