# C1 canonical composed impact record — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7. A pure staging function
constructs an ordered list of breaking and semantic-only consumer causes and
computes SHA-256 over canonical JSON of the base composed generation id,
five candidate layer fingerprints and entries. Entry order does not change
the preview fingerprint. A different base, candidate fingerprint or cause
does. An empty entry list requires no administrator confirmation, while its
fingerprint remains bound to the candidate. This module does not classify
consumers or authorize a commit; owning-layer validators must supply entries.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Two causes require confirmation; reversed order has the same digest; changed base, layer fingerprint or cause has a different digest; empty impact needs no confirmation. |
| Boundaries | Empty versus one or two causes, exactly five layer refs, reversed refs, Layer-7 extension consumer, duplicate cause. |
| MC/DC | Base change alone, candidate change alone and cause change alone each alter the fingerprint; no entries independently clears confirmation. |
| Property | Hypothesis generated 20 unique cause lists of length 0–7; reversal preserved the fingerprint and confirmation followed emptiness. |
| Mutation | Omitting the base, candidate fingerprints or entry causes from the hash each failed the focused tests. |

Focused tests: 4 passed. Full V3 suite: 3,667 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint/format, mypy 177 sources and diff
check passed. No live HA run or cross-layer classification.
