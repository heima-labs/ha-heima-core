# C1 normalized edge to manual-control event

Planning source: read-only `b74eb49b`, Layer 0 §5.1.1/§5.1.1.1. A normalized
channel edge with `origin="manual"` and a matching closed proof class is
translated into the already verified manual-control producer input. The
bridge passes the exact normalized edge id and observation instant, so the
state projection and event can share their join identity. A direct
authenticated command requires a verified `UserActor`; an approved physical
control carries none. External/unknown physical changes produce no manual
event. The trusted HA/core ingress still proves the origin and mints the
edge; a public value object's fields are never treated as authentication.

## Decision table

| Edge origin/proof | Actor | Result |
| --- | --- | --- |
| Manual/direct authenticated | `UserActor` | one event, exact edge id/time |
| Manual/approved physical | absent | one event, physical actor |
| External or unknown | absent | no manual event |
| Manual/direct authenticated | absent | reject |
| Manual/approved physical | present | reject |
| Manual with empty changed facets | valid | reject |

## Five techniques

- **Decision table:** all rows above are exercised by focused tests; retry
  of the same normalized edge yields no second event.
- **Boundary values:** one physical change versus no changed facet;
  first emission versus duplicate; matching versus missing actor; manual
  versus external origin; exact edge id and instant preservation.
- **MC/DC:** with a changed edge and valid proof held fixed, changing only
  manual origin changes emission. With manual origin fixed, the actor/proof
  pairs independently toggle valid emission. The changed-facet guard is
  varied with the same valid manual proof and actor.
- **Property based:** seeded Hypothesis samples the six valid closed
  origin/proof classes with matching actor presence and asserts only manual
  origins emit, while every emitted event keeps the edge id and instant.
  The underlying normalizer suite separately generates report sequences.
- **Mutation testing:** temporary edits with guaranteed restoration killed
  four selected mutants: bypassing nonmanual filter (1 focused failure),
  bypassing changed-facet guard (1), replacing edge id with epoch id (1),
  and reversing actor/proof routing (4). No selected mutant survived.

Eighteen focused and 4,352 full V3 tests pass with seed 3145. Full static
gates are in the final implementation checkpoint. No live HA test or HA
provenance assertion.
