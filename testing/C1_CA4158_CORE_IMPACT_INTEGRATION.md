# C1 CA4-158 core producer impact integration

Date: 2026-10-25. Planning `ed46e7a` was clean and read only. Layer 2
§§2.5, 2.8.1, 2.9 and §9 own the three versioned core producer projections.

The staged candidate now carries immutable core records and exposes their exact
claim signatures to consumers. The Layer-2 delta compares their stable ids and
semantic fingerprints alongside ordinary Sensor and Fusion producers. A guest
keyword change marks only `layer2.household.guest_stay` directly impacted,
forces that state key to be rewritten, and classifies its exact consumer as
`semantic_only`. Changing guest room defaults has the same producer scope.
The first tracked resident removes `layer2.presence_household.untracked` and
adds the generated household Fusion producer.

The canonical archive includes a fifth `resolved_execution.core_producers`
map. The strict reader rejects an old four-map envelope; restage compares
exactly against newly staged versioned signatures. Composed Layer-0 bootstrap
code-upgrade classification and activation remain separate work.

## Test design and evidence

| Technique | Evidence |
|---|---|
| Decision table | Zero tracked residents produces three core records; one tracked resident produces two and a Fusion. Guest keywords and defaults affect only guest stay; other core signatures remain equal. Archive valid, absent, malformed and changed maps have distinct expected outcomes. |
| Boundary values | No calendar source yields empty lists, zero/one tracked resident switches producer, empty/default guest rooms, empty/three-entry archived core map, empty id and malformed digest. |
| MC/DC | The core extractor independently rejects either invalid staged input. The optional presence record depends on the tracked-resident condition. Archive envelope type and required-key conditions are exercised independently. |
| Property based | Seeded keyword normalization variants retain the same signature; presentation-only room-name variants retain the core signatures while the full definition changes. |
| Mutation | Three pure extractor, three archive, and three candidate/impact/signature mutations were killed in isolated runs and restored. No selected survivors. |

Regression tests failed before each implementation slice. Focused integration
tests passed, and the full V3 suite passed with 3,944 tests at Hypothesis seed
3145. Ruff, mypy, format and diff checks passed after final formatting.
No live Home Assistant test, planning edit, push or merge.
