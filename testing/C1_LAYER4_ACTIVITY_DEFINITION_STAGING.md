# C1 Layer-4 initial activity definition staging

## Contract and bounded implementation

Planning `b74eb49b`, Layer 4 §§4.1–4.2 and 9.4–9.7. The new pure staging
function validates the four initial `activity` claim parameters, registered
kind/version and room scope; materializes independent exact state claims and
positive-only `active` value contracts. It validates the minimum representable
same-room inputs: one typed cooking heat-source anchor; resolved semantic
occupancy for sleeping, relax and working; and optional typed direct sleep
session anchor. The three indirect profiles contribute potential exact
signal-consumer targets. The future composer passes a target to the existing
route staging only when its optional Layer-3 contract is installed. Sleeping
with a direct anchor remains valid without that contract; relax and working
can stage without one but have no positive runtime route. Their same-cycle occupancy
dependencies remain DAG nodes for later composition with the room-occupancy
producer. No evaluator runs and no generation activates.

At initial staging, the old unsuffixed `appliance.cooking_heat_source_active`
shape represented only one exact claim per room. CA4-160 subsequently defined
the per-source suffixed namespace; the addendum below supersedes that initial
limitation. Optional cooking context bindings still await a concrete closed
core schema; this prerequisite stages the direct route only. Signal payload, TTL, contradiction, priority
and domestic-work evidence-family checks belong to later runtime/Layer-3
composition, not this definition-shape staging.

## Five-method test evidence

| Decision-table row | Candidate | Result |
| --- | --- | --- |
| 1 | All four registered room profiles, exact inputs | Four independent claims; three signal consumers |
| 2 | Direct sleep session present with boolean Layer-2 claim | Sleeping claim staged |
| 3 | Missing or wrong-type required input | Reject |
| 4 | Unknown profile/version, illegal/unregistered room | Reject |
| 5 | Duplicate id/output or unknown claim/semantic parameter | Reject |
| 6 | Disabled valid definition | No output claim |

Boundary analysis: empty and one required binding, optional sleep anchor
absent/present, exact versus foreign room, current versus next version,
registered versus missing profile, and one through four independent output
claims. The same-room and schema boundaries are checked without evaluating
runtime state values.

MC/DC: the compound claim-parameter shape decision varies parameter count
while retaining the expected name, then varies the name with count fixed at
one; both reject independently. The optional sleep-anchor branch varies
profile and binding count separately through the sleeping-with-anchor,
sleeping-without-anchor and non-sleeping-extra-binding cases. Separate scope
and registered-room checks each independently reject a candidate.

Property-based test: Hypothesis permutes the four valid definitions; the
exact claim and signal-consumer order remains deterministic under seed 3145.

Mutation test: `tests/v3/mutation_semantic_activity_definition_staging.py`
copies source/tests into an isolated directory and killed four selected
mutants: skip version, skip room scope, skip input value contract, omit signal
consumers. No survivors in this selected scope; this is not a global score.

## Verification and limits

Before implementation, the new tests failed collection because the staging
module did not exist. Focused command:
`.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
tests/v3/runtime/test_semantic_activity_definition_staging.py
tests/v3/runtime/test_semantic_room_definition_staging.py
tests/v3/runtime/test_semantic_signal_route_staging.py --hypothesis-seed=3145`
passed 37 tests. Ruff lint/format passed, mypy passed 240 sources, and four
selected mutants were killed. The shared full V3 suite passed 4,459 tests with
seed 3145. `git diff --check` passed. No live HA test, planning edit, push or merge.

## CA4-160 addendum — per-source cooking anchors, 2026-10-27

Planning `e1fc0acc` (read only), Layer 2 §3 and Layer 4 §§9.4/10, reserves
`appliance.cooking_heat_source_active.<id>` for exact same-room boolean
sources. The cooking definition now accepts one or more such distinct
bindings, permitting cooktop and oven claims in the same kitchen. It rejects
the unsuffixed base, another family or extra segment, a non-Layer-2 origin,
foreign room, missing or non-boolean contract, duplicate fact type and
duplicate slot id. Each suffix must correspond to its stable Sensor/Fusion id
at the Layer-2 producer staging boundary; this activity helper receives only
the exact claim/contract map and cannot independently prove producer identity.

Decision-table rows: one valid anchor and two valid distinct anchors stage
one `activity.cooking` claim; zero anchors, unsuffixed or wrong-family fact,
other room, wrong origin, missing/wrong contract and either duplicate reject.
Boundary checks cover 0/1/2 anchors and a generated range of 1–8 distinct
suffixes; the exact three-segment family is tested against two and four
segments. For MC/DC, the family guard varies the prefix with segment count
fixed and then the segment count with prefix fixed; the duplicate guard
varies repeated fact type and repeated slot id independently. The
Hypothesis relation reverses any generated valid anchor list and asserts
identical staged claim/contract output (seed 3145). The regression suite
failed seven tests against the prior one-anchor unsuffixed implementation for
the expected schema mismatch before the change, then passed 21 focused tests.

The isolated mutation script killed seven selected mutants total, including
three new CA4-160 mutants that skip family, duplicate and boolean-contract
checks. Ruff lint/changed-file format, mypy 242 sources and diff check passed.
Shared full V3 suite: 4,493 passed with seed 3145. No live HA test, planning edit,
push or merge.
