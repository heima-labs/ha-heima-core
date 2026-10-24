# C1 Layer-2 durable record staging — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and Layer 2 §2.5. A validated
Layer-2 candidate supplies the exact bytes and SHA-256 definition fingerprint
for its staged layer record. The helper rejects a different candidate type,
altered digest, or nonbytes definition. The SQL roundtrip reads the same bytes
in a composed history transaction with four fixture records. Those fixtures
do not establish Layer 3–6 validation, a real composed generation or pointer
activation. The projection still needs a reversible decoder for restart.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Valid candidate stages; wrong type and changed digest reject; valid record passes SQL roundtrip. |
| Boundaries | One Room, generated display names, missing byte type and mismatched digest. |
| MC/DC | Valid bytes and digest accept; valid bytes with wrong digest reject; nonbytes with original digest reject. |
| Property | Hypothesis generated 15 display names; each stored fingerprint matches SHA-256 of stored bytes. |
| Mutation | Three targeted mutations killed: omit digest guard, alter staged bytes, use a wrong Layer-2 generation ID. |

Focused storage tests: 22 passed. Full V3 suite: 3,657 passed with
`--hypothesis-seed=3145`; two benign pytest rewrite warnings. Ruff lint and
format, mypy (176 sources), and `git diff --check` passed. No live HA run.
