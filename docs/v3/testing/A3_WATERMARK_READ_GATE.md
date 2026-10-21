# A3 — accounted watermark gates historical completeness, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.4. A failing regression
showed that the composed historical reader could return complete coverage
without any durable continuity watermark. New
`ReadContinuityWatermarkCoverage` reads the watermark in the same SQLite
transaction as facts and other continuity metadata. A complete result
requires a valid durable watermark at or beyond the request end and matched
accounting acknowledgement supplied by the owner. Missing, malformed,
lagging or unacknowledged watermark evidence yields
`continuity_metadata_unknown` at the request start. The pure and SQLite
result composers now require this independent coverage input.

| Technique | Evidence |
|---|---|
| Decision table | Missing, lagging, malformed or unacknowledged watermark is unknown; acknowledged watermark through the end is complete. |
| Boundary values | Watermark exactly at the inclusive request end is enough; one second earlier is not. |
| MC/DC | Durable time and matched acknowledgement independently control completeness. |
| Property | Hypothesis seed 3145 varies watermark time from 0–30 seconds against a fixed request ending at 20. |
| Mutation | Reader 3/3, SQLite owner 4/4 and pure composer 4/4 selected mutants killed. |

Focused watermark and composer suites: 18 passed. Full V3 3,014 passed
(seed 3145); mypy 103 sources, Ruff lint/format and diff check passed.
