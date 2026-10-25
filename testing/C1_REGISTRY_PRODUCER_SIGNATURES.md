# C1 staged Sensor/Fusion producer signatures

Planning `aa8ed5b` was clean/read only. Layer 0 §4.7 needs producer claims,
value contracts and execution semantic fingerprints for its staging-only
dependency index. `registry_producer_signatures` now exposes an immutable exact
claim map from one validated `RegistryCandidate`, using the Sensor/Fusion
contracts and own semantic fingerprints already staged by Layer 2. It does
not include core static context claims; those need their producing owner's
semantic signature. Transitive Fusion invalidation remains the responsibility
of the existing Layer-2 producer delta.

Regression first: the focused test failed at import before implementation.
Decision cases: Sensor plus Fusion both present; optional Fusion absent;
presentation-only Sensor rename unchanged; reliability edit changes the Sensor
execution fingerprint without changing its value contract. Boundaries include
empty optional Fusion inventory, exact location and claim keys, and mutation
rejection on the returned map. The only compound decision introduced is the
duplicate-claim guard, whose false path is exercised by staged candidates;
the true path cannot be constructed through valid staging because the owner
already rejects duplicate producer claims. A seeded Hypothesis property varies
the optional Fusion and asserts it adds exactly its own claim. Three temporary
source mutations (omit Sensors, omit Fusions, replace Sensor fingerprint) were
killed by the focused tests and restored.

Focused: 3 passed. Combined full V3 suite: 3,887 passed with Hypothesis seed
3145. Ruff lint/focused format, mypy 196 sources and diff check passed. No
live HA test, planning edit, push or merge.
