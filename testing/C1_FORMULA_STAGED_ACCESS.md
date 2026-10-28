# C1 Formula staged input and Topology access (CA4-162 foundation)

Owner: planning `38f75c07`, Layer 2 §2.5, §5.3, §9; CA4-156 order remains
`compile_configuration` → `declare_output_contract` → `validate_binding`.

Core `validate_binding` now receives five arguments: the rule, strategy,
compiled configuration, exact ordered `StagedFormulaInput` tuple, and one
`FrozenTopologyView` built from the candidate Topology. Each input carries
its already declared `FactValueContract`, producer kind/id, and Sensor
evidence admission/group only for a staged evidence Sensor. A self-memory
position receives the step-2 declared output contract and the Fusion rule's
identity. The view exposes closed immutable opening records and semantic
fingerprints, without registry lookup or HA I/O.

The Fusion execution fingerprint includes the canonical complete
`ResolvedFormulaPlan`, including validator-enriched configuration. Existing
numeric core validators accept the new signature and validate the ordered
contracts; they do not use Topology. This slice does not yet register the
physical-evidence or solar formulas. Their validators must read the new
arguments, return canonical enriched plans and bump their semantic core
version when installed. Composed activation/impact is also still open.

## Five methods

- **Decision table:** Sensor input yields its exact profile; previous-cycle
  self input yields the declared output contract; a validator receives a
  frozen opening view; missing candidate Topology rejects a Formula; an
  unrelated Sensor/opening leaves a selectively resolved plan unchanged.
- **Boundary values:** empty Topology is a valid frozen candidate for numeric
  formulas; selected opening orientation north→east changes its fingerprint;
  one unrelated opening does not change the selected opening plan. The
  numeric tests cover two ordered inputs and the self slot at its exact index.
- **MC/DC:** `StagedFormulaInput` evidence admission is varied independently
  across producer kind, allowed admission value and present group while the
  other applicable fields stay valid. The no-admission/group combination is
  varied separately. Formula staging's self-reference and Sensor branches
  are exercised by the existing self-memory and new evidence-profile cases.
- **Property based:** Hypothesis generates nonempty correlation-group strings
  (12 examples, seed 3145, shrinking enabled) and checks identical restage
  yields the same Fusion fingerprint while a distinct resolved group changes
  it. Existing numeric property cases still pass under the new signature.
- **Mutation testing:** isolated temporary source/test copy,
  `tests/v3/mutation_formula_staging_access.py`; four selected mutants killed:
  admission dropped, correlation group dropped, resolved plan removed from
  fingerprint, selected opening orientation dropped. No selected survivor.

## Verification

- Focused Fusion/numeric tests: 61 passed, seed 3145.
- Full V3 suite: 4,647 passed, seed 3145 (an earlier run found one legacy
  four-argument test fixture; it was corrected before the final green run).
- Ruff lint/format on V3 source/tests, mypy on 257 V3 source files and diff
  check passed after final formatting.
- No live HA test, planning edit, push or merge.
