# C1 semantic static candidate composition

## Contract and bounded implementation

Planning `e1fc0acc` (read only). The pure `stage_semantic_static_candidate` composes
the currently supported casa, room-occupancy and four activity definitions
against the exact staged Layer-2 value-contract inventory. It checks resolver
identity across all three kinds, merges typed claims, and topologically stages
one semantic DAG. It also freezes the casa transition adapters and resolves
registered indirect routes only to installed exact semantic consumers. An
unregistered indirect contract remains a staging error even with no consumer.
This result has no evaluator, activation authority or runtime generation.

## Five-method test evidence

Decision table: room plus sleeping stages two ordered claims and its installed
signal route; the same definitions without a signal contract still stage; casa
presence stages an exact Layer-2 binding and transition adapter; an unresolved
upstream, duplicate id, unknown kind, non-candidate or unapproved route rejects.

Boundary tests use zero/one installed routes, one/two DAG claims, a casa-only
claim, and disabled duplicate identities. MC/DC varies the route installation
condition independently of valid consumer staging, and varies missing
upstream, duplicate identity and unknown kind with otherwise valid definitions.
Hypothesis permutes room and sleeping definitions and verifies the same DAG
and route under seed 3145. Four selected isolated mutants were killed:
duplicate-id guard, room-node omission, activity-node omission and installed
route omission. This selected scope is not a global mutation score.

The test initially failed collection because the composer module was absent.
Eight focused and 4,493 shared V3 tests passed with seed 3145. Ruff,
mypy on 243 V3 sources and diff check passed. No live
HA test, planning edit, push or merge.
