# C1 normalized Actuator observation edge

Planning source: read-only `b74eb49b`, Layer 0 §5.1.1.1. The process-local
normalizer accepts a complete canonical facet snapshot and a closed origin
proof class supplied by a trusted HA/core adapter. It starts a per-channel
epoch on the first available report, emits no edge for that baseline or an
identical report, and mints an opaque edge id with strictly increasing
revision for each changed snapshot. Unavailability discards the prior epoch;
the next available report is a new baseline. It cannot itself authenticate
HA users, recognize direct device commands or validate a core physical
adapter. Construction of `VerifiedObservationOrigin` alone grants no trust.

## Decision table

| Channel observation | Origin proof | Result |
| --- | --- | --- |
| First available after start/gap | closed pair | baseline; no edge |
| Identical canonical facets | closed pair | no edge or revision |
| Changed facets | closed pair | one edge, exact sorted changed keys, next revision |
| Any observation | origin/proof mismatch | reject before mutation |
| Missing/duplicate/noncanonical facets | closed pair | reject before mutation |

## Five techniques

- **Decision table:** tests exercise every row, two independent channels and
  a new epoch after unavailable.
- **Boundary values:** first, duplicate and next changed report; one versus
  two channels; 64-byte facet key accepted and 65-byte key rejected; empty,
  duplicate and out-of-order facet sets rejected.
- **MC/DC:** the changed-edge decision varies baseline existence and facet
  equality independently. Origin validity varies proof class while origin is
  fixed; invalid combinations reject before a channel revision changes.
- **Property based:** Hypothesis generates 1–30 Boolean facet reports and
  checks emitted edge count equals adjacent changes, revisions are 1..N, and
  edge ids are distinct. Seed 3145, shrinking enabled.
- **Mutation testing:** isolated temporary-copy runner
  `tests/v3/mutation_actuator_observation_edge.py` killed four selected
  mutants: duplicate suppression, unavailable epoch reset, manual proof
  restriction, and revision increment. No selected mutant survived.

Twenty-five focused and 4,323 full V3 tests passed with seed 3145. Ruff
lint/format, mypy 228 sources and diff check passed. The boundary's future
trusted HA/physical adapter and manual-control event linkage remain open.
