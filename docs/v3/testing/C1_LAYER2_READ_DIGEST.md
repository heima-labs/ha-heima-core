# C1 Layer-2 durable read digest — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and Layer 2 §2.5. A persisted
Layer-2 record uses SHA-256 of its canonical definition bytes as its full
fingerprint. The history reader already checked record versus manifest and
canonical JSON syntax. It now also checks the byte digest before returning
the unvalidated composition. Other layer readers retain their own staging
responsibility. This does not reconstruct a typed Layer-2 candidate.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Canonical matching bytes accept; changed stored fingerprint, malformed JSON, and canonical changed bytes reject. |
| Boundaries | Empty history, latest record, one changed Layer-2 record, and unchanged Layer 3–6 fixture records. |
| MC/DC | Matching layer/fingerprint accepts; Layer-2 mismatch rejects; other-layer fixture fingerprints remain outside this Layer-2 rule. |
| Property | Existing Hypothesis 1–5 composition histories select the latest and return its five records; Layer-2 fixture fingerprints now bind the actual bytes. |
| Mutation | Removing the digest check, checking the wrong layer, and reversing digest comparison each failed the focused reader tests. |

The new regression test failed against the old reader because altered
canonical bytes were accepted. Focused reader, record and startup tests:
48 passed. Full V3 suite: 3,658 passed, seed 3145, with two benign pytest
rewrite warnings. Ruff lint/format, mypy 176 sources and diff check passed.
No live HA run.
