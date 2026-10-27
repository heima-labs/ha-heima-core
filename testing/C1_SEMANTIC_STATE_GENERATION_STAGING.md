# C1 semantic state generation staging

## Contract and scope

Planning `e1fc0acc`, Layer 4 §4.2, §5.1 and §8; Layer 0 §4 and §4.7, read only.
This staging pass joins the Layer-2 registry candidate's state and event claims
with the Layer-4 static candidate's exact DAG claims and casa transition event
declarations. It asks ordinary Layer-0 producer composition to detect type,
location and owner conflicts. It checks the manifest's Layer-2 generation id
and fingerprint against the staged registry and its Layer-4 fingerprint against the trusted
semantic definition owner's supplied fingerprint. The supplied per-resolver
execution fingerprints must exactly cover enabled DAG resolver ids and be
lowercase SHA-256 hex. Their provenance is assigned to fixed-source
`semantic_resolver` registrations. Existing `PreparedStateProducerGeneration`
ports fence `build` against the coordinator's active pointer.

The pass does not calculate the Layer-4 generation or per-resolver execution
fingerprints, prove a durable commit, install a pointer, evaluate the DAG,
or emit transition episodes. Those remain owner/coordinator obligations.
The prepared producer snapshot contains only Layer-4 fixed-source registrations,
although its composition includes Layer-2 claims. It is therefore a fenced
Layer-4 prerequisite, not an activatable complete producer generation. Before
the composed swap, the owner must prepare one generation containing the trusted
Layer-2 registrations as well as these Layer-4 registrations against the same
claim inventory and manifest.
The current Layer-4 spec requires fingerprints but does not specify a canonical
per-resolver execution-fingerprint payload, so this pass accepts trusted
fingerprints rather than inventing one.

## Five-method evidence

Decision table: matching Layer-2 id and Layer-2/Layer-4 fingerprints, exact resolver-id map
and nonconflicting claims stage; a mismatched lower or semantic generation,
missing/extra resolver id, malformed digest or competing Layer-2 type claim
rejects before port use. With no semantic definitions, only lower claims
remain and no semantic port is prepared. A casa presence resolver adds its
two exact transition event declarations.

Boundary values: zero, one and two semantic claims; zero and two transition
events; 63/64-character and nonhex fingerprints; absent and extra resolver
keys. MC/DC: candidate type alternatives, independent lower and semantic
fingerprint equality, resolver membership, digest length and character checks
are varied by tests while the other preconditions hold. The type/owner
conflict is independently exercised with otherwise valid candidates.
Hypothesis permutes the two semantic definitions with reproducible seed 3145
and asserts the same staged claim cardinality and exact DAG claim order.
Six selected isolated mutants target the three manifest checks, resolver membership,
semantic provenance and transition event composition; all were killed.

Regression-first: the focused test initially failed collection because the
module did not exist. Seven focused tests and 38 tests in the adjacent semantic
candidate/state-producer subset passed with Hypothesis seed 3145. The six
selected mutants were killed. Ruff lint/format passed; mypy passed on 246 V3
source files; `git diff --check` passed. The shared full V3 suite passed 4,513 tests with seed 3145. This is a prepared snapshot only; a local unit test does
not demonstrate live Home Assistant activation.
