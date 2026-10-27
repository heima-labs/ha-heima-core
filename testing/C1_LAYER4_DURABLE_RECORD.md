# C1 Layer-4 durable semantic record — 2026-10-27

## Contract and scope

Planning `c9a4dd8a`, Layer 4 §4.2 (CA4-161, `L4-RESOLVER-SCOPE`) and Layer 0 §4.7 (`L0-COMPOSED-GENERATION`). `stage_layer4_semantic_record` accepts a genuinely staged `StagedSemanticStaticCandidate`, checks the semantic generation fingerprint against the canonical ordered `[resolver_id, definition_fingerprint]` list, and archives the **full resolved definitions**, including definitions, resolved kind versions and their fingerprints. The generation fingerprint is defined over the identity list, not over the full archive envelope. This record can be supplied to a future composed transaction; it does not create a manifest or activate anything.

Archive decoding, bootstrap restaging against current core kinds, code-upgrade invalidation and diagnostics remain open. The record method rejects an empty generation id or a candidate with a mismatched generation digest. The empty valid semantic generation archives as `[]`.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Valid staged candidate → full archive/ref; wrong generation digest → reject; non-staged candidate → reject; empty id → reject; changed core version or enabled state → distinct generation identities. |
| Boundary values | Zero, one and two resolved definitions; empty versus nonempty id; first and second core implementation versions. |
| MC/DC | The id gate has independent non-string/empty-string conditions; the digest mismatch gate is a single atomic condition. Candidate type and digest corruption are independently exercised. |
| Property-based | Twelve generated definition-order choices with seed 3145; staging canonical order yields identical archive bytes and reference fingerprint. |
| Mutation | `python tests/v3/mutation_layer4_semantic_record.py`: green baseline, 3/3 selected mutants killed by actual pytest failures (skip digest, archive only fingerprints, accept empty id). |

## Verification

- Focused record tests: 5 passed.
- Full V3 suite: 4,577 passed with Hypothesis seed 3145.
- Ruff lint/format, mypy on 250 sources and `git diff --check` passed.
- No live HA test; the record has not been installed in an active manifest.
