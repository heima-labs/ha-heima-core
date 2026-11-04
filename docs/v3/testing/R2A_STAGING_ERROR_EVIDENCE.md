# R2a staging error evidence

Scope (Claude): `fusion_staging.py`, `physical_evidence_formula.py` (staging checks only; the
runtime `compute_physical_evidence` is unchanged) and `formula_registry.freeze_formula_configuration`
on `feat/v3-implementation`, after `73a98293`.

Source typing: every Fusion staging check raises `StagingFailure` with a code, a Fusion payload
pointer and closed `params`; no code or path is read from exception text.
- Pointers follow the Fusion payload: `/fusion_id`, `/inputs/<i>[/fact_type|/where]`, `/where`,
  `/stability[/to_true|/to_false|/unavailable_grace]`, `/configuration[/bindings/<i>/<field>]`.
  Fields the physical payload does not author use the `FusionRule` field names at the top level
  (`/produces`, `/strategy`, `/formula_id`, `/min_available`, `/weights`, `/threshold`,
  `/min_available_weight`); a change set cannot reach these checks today.
- Contract-level validators (`validate_fact_type`, `Location`, `Window`, `canonical_json_bytes`)
  are wrapped at the call site, which fixes the code and the pointer.
- Rule-level failures are bound in `stage_fusion_candidates` to `("layer2", "fusion_rule",
  fusion_id)`; candidate-level failures (shared Rooms/Topology, core context claims, Person plan)
  stay unbound with no path. A dependency cycle is bound to its smallest unordered rule.
- The formula callbacks emit absolute Fusion pointers (`/configuration/...`, `/inputs/<i>`);
  `freeze_formula_configuration` reports the offending element (`/configuration/x/1`), nesting
  depth (`max: 8`) and size (`max: 16384`).
- Cooking heat source check: pointers `("/fusion_id", "/where", "/configuration")`.
- "Binding indices must cover every input once" became a per-binding `out_of_range` on
  `/configuration/bindings/<i>/input_index`: equivalent, since compile already guarantees unique,
  nonnegative indices and the binding count equals the input count.
- `params` keep the Layer 0 §4.7 vocabulary (`min`, `max`, `reference_kind`); a positive bound is
  `{"min": 0}`, as in CA4-180's `to_false` scenario.

Tests: `test_r2a_error_contract.py` (72 cases: FusionRule, Stability, FormulaStrategy and
configuration pointers; every staging check with its bound rule; candidate-level failures;
dependency order; formula input producer kinds; Zone sources; depth and size boundaries) and
`test_physical_evidence_formula.py` (compile, declare and binding cases now assert code, path and
params; corroborating-group boundaries). Guard:
`test_every_fusion_payload_mutation_fails_typed_and_bound_to_its_edit` applies delete/null/int/
negative/empty/list/dict/bool/text to every payload pointer of the lab change set's two
`fusion_rule` edits (over 400 cases); every failure is a `StagingFailure` already bound to the
mutated edit, with no test-side binding.

Mutation (`fusion_staging`: the changed `__post_init__`s, helpers, `_validate_strategy`,
`_fusion_semantic_fingerprint`, `_summarize_stability_paths`, `stage_fusion_candidates`;
`physical_evidence_formula`: `_weight`, compile, declare, binding; `formula_registry`: `_freeze`,
`freeze_formula_configuration`): 2,328 mutants, **1,954 killed, 374 surviving**:
- 287 change only the log-only message (282 found by the triage script, 5 in `_identifier` and
  `_location`, whose message is an f-string or a variable);
- 31 on `_fusion_semantic_fingerprint` projections (25) and `_summarize_stability_paths` (6):
  lines R2a did not change, pre-existing fingerprint/ordering gaps, out of R2a scope;
- 9 on the fingerprint's "requires its staged binding" raise, 15 on "value contract
  unavailable in DAG order" and 11 on "Formula cannot bind a structured input": unreachable
  defensive checks (every formula rule has a plan; DAG order and the producer check guarantee
  each contract; structured inputs come only from core context claims, rejected earlier);
- 11 `cast(...)` changes (runtime no-op), 1 `positive=None` for `False` (falsy), 6 `zip(strict=…)`
  after an equal-length check;
- 1 `output_by_key[key] = ""` for a structured core claim (it can never be an input, so no edge
  is built from it); 2 in the binding's Sensor-profile condition (`correlation_group is None`
  and `not parts[2]`), unreachable because `StagedFormulaInput` and `validate_fact_type` already
  reject them.

Gates: 5,107 V3 passed; Ruff format/check (`ruff-v3.toml`); mypy (309); economy `--check`;
`git diff --check`.
