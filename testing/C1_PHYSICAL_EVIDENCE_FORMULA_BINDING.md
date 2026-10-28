# C1 physical-evidence Formula binding (CA4-162)

Owner: planning `38f75c07`, Layer 2 §2.5, §5.3 and §9.

The core registration for `physical_evidence.weighted_evidence` now compiles
its exact configuration, declares a boolean output from partial contracts,
then validates the full staged inputs and returns an immutable
`ResolvedPhysicalEvidencePlan`. The validator reads admission and correlation
group only from ordered `StagedFormulaInput` records; it receives the frozen
Topology argument but makes no Topology read. It requires one profiled Sensor
per binding, contiguous one-to-one indices, exact `occupancy.evidence.<kind>.<sensor_id>`
same-scope room or casa inputs, boolean contracts, no previous-cycle input,
and exact `occupancy.physical` output. Configured bindings are resolved in
input order. The full plan enters the Fusion execution fingerprint through
the CA4-162 staging path; changing a staged profile changes that fingerprint.

When no positive true dwell is configured, one corroborating group's maximum
true weight cannot meet the instant threshold by itself. A positive dwell
permits that configuration. The existing pure physical-evidence compute path
remains the runtime implementation. Directional `Stability` now admits a
Formula strategy when its staged output contract is boolean; the prior
constructor restriction contradicted this Formula's specified fast-on,
slow-off configuration.

## Five methods

- **Decision table:** valid room and casa profiled Sensor configurations
  resolve; missing/extra binding indices, wrong producer/suffix/scope,
  previous-cycle input, nonboolean contract and wrong output reject; a
  single corroborating group at the instant threshold rejects without true
  dwell and passes with positive dwell.
- **Boundary values:** one input at `true_threshold` exactly; one missing
  index; two inputs with one changed profile; `to_true=None` versus a
  positive five-second window. The configuration compiler's existing tests
  cover numeric threshold and weight bounds.
- **MC/DC:** profile validation varies producer kind, fact suffix, boolean
  contract and admission independently. The single-group guard varies
  positive true dwell and group weight relative to threshold while other
  staged fields remain valid.
- **Property based:** seeded Hypothesis generates admission and nonempty
  correlation group (12 examples, shrinking enabled); resolved plans retain
  the exact staged values for immediate sources, while corroborating-only
  instant-threshold cases reject.
- **Mutation testing:** isolated temporary source/test copy,
  `tests/v3/mutation_physical_evidence_binding.py`; four selected mutants
  killed: admission dropped, group dropped, corroborating threshold bypassed,
  binding-index coverage bypassed. No selected survivor.

## Verification

- Focused physical/Fusion tests: 72 passed, seed 3145.
- Full V3 suite: 4,658 passed, seed 3145.
- Mypy on 257 V3 source files passed. Ruff lint/format and final diff check
  are rerun before commit.
- No live HA test, planning edit, push or merge.
