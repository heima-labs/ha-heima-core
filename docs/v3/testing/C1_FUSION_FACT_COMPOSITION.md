# C1 single Fusion fact composition — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5–7 and Layer 0 active producer
fencing. `build_fusion_fact` receives one staged rule and its ordered resolved
facts. It uses the generic or version-matched core Formula evaluator, derives
the stable current route, verifies the analyzer port's staged output and
source identity, then builds a normal Layer-1 `HouseFact` through the exact
installed-generation port. It returns a separate producer-violation flag
for the Layer-0 diagnostic owner.

Five-method evidence:

- **Decision table:** generic available/missing/invalid boolean, valid
  Formula, stale formula version or configuration, inactive generation,
  mismatched input or analyzer identity.
- **Boundaries:** zero versus one input; one matching versus mismatched
  version/configuration; available confidence versus unavailable result.
- **MC/DC:** installed generation, producer identity and Formula id/version/
  configuration independently gate emission; result availability and
  violation flag remain independent.
- **Property based:** generated numeric Direct values retain their values
  and confidence without changing the source route.
- **Mutation:** three selected mutants killed for wrong analyzer id, stale
  Formula version and discarded producer diagnostic.

Focused 10 and full V3 3,451 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 153 sources and diff
check passed. This joins one resolved rule only; stability, DAG orchestration
and active candidate composition remain open.
