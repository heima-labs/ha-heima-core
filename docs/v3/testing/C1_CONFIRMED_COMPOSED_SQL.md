# C1 confirmed composed SQL write — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7. A wrapper around the composed
SQL write verifies that manifest base, five layer refs and impact fingerprint
match the canonical reviewed preview. Within the same SQLite transaction it
reads the latest committed base and enforces the confirmation guard before
the underlying manifest/layer write. A bit-identical replay of a committed
manifest remains a no-op under the underlying write's content checks. The
caller still owns actor authentication, staged layer validity, impact
classification, writer-host settlement and cycle-boundary owner activation.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Matching review commits and exact retry is no-op; absent/stale review, stale base and mismatched manifest preview reject. |
| Boundaries | First composition with no base, zero versus one impact entry, zero versus five persisted layer records after rejection. |
| MC/DC | Matching base and reviewed digest accept; stale base alone, missing review alone or changed manifest fingerprint alone independently reject. |
| Property | Hypothesis generated 12 combinations of 0–4 impact entries and presence of a reviewed digest; SQL row count equals one exactly when review is unnecessary or present. |
| Mutation | Bypassing transaction-time confirmation, ignoring manifest/preview binding, and disabling exact replay each failed focused tests. |

Focused SQL tests: 6 passed. Full V3 suite: 3,675 passed with seed 3145 and
two benign pytest rewrite warnings. Ruff lint/format, mypy 177 sources and
diff check passed. No live HA run or active pointer swap.
