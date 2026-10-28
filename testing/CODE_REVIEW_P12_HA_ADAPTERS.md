# P-12 HA adapter classification — 2026-10-28

| Explicit `TypeError` guards | Count | Reason |
| --- | ---: | --- |
| Removed | 64 | Typed internal owners, prepared records, callbacks, loop members and results |
| Converted to `ValueError` | 2 | Closed binding variant is a semantic rule |
| Kept | 12 | HA state, service and registry input shape |
| Kept | 1 | Configured database path |
| Kept | 1 | Private calendar-view constructor (F-01) |
| Kept | 1 | Non-boolean numeric timer delay (F-04) |

Eight obsolete `TypeError` assertions and one whole test case were removed.
Length, canonical fingerprint, facet-key and lifecycle-state checks remain.
The nullable staged observer fingerprint is narrowed by an explicit absence
check and `ValueError`; this is a semantic precondition, not a type check.
The code-economy guard metric excludes `adapters/ha/` as a trust-boundary path;
its baseline remains 663, with 41 modules lacking a production importer.
