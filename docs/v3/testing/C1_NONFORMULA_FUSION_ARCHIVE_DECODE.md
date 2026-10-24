# C1 non-Formula Fusion archive decode — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §5. Archived Direct, Precedence,
Unanimity and Weighted Quorum declarations reconstruct typed FactRefs,
strategies, weights, Location and both Window and directional Stability.
Fresh Fusion staging must still validate sources, DAG order, producer claims
and semantic fingerprints. FormulaStrategy is deliberately rejected by this
decoder while its claim/unit validator contract awaits Claude.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | All four non-Formula strategies restage with the same fingerprint and order; absent producer, unknown strategy/tag/field set, malformed input list and invalid temporal flag reject. |
| Boundaries | One input and one rule; Window versus three directional Windows; one quorum weight and its threshold. |
| MC/DC | Valid strategy and input list accept; unknown strategy alone or malformed input list alone reject; missing producer alone prevents staging. |
| Property | Hypothesis varies positive quorum weight and verifies exact reconstruction. |
| Mutation | Accepting malformed input list, defaulting unknown strategy and discarding temporal flag each failed focused tests. |

Focused tests: 10 passed. Full V3 suite: 3,735 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint and focused format passed; mypy 184
sources passed. Repository-wide Ruff format still reports the two previously
committed Fusion files identified in `C1_MAPPING_SENSOR_ARCHIVE_DECODE.md`.
Diff check passed. No live HA run or complete Layer-2 bootstrap.
