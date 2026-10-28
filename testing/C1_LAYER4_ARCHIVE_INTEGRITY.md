# C1 Layer-4 archive integrity — 2026-10-28

## Contract and scope

Planning `c9a4dd8a`, Layer 4 §4.2 (CA4-161, `L4-RESOLVER-SCOPE`) and Layer 0 §4.7 (`L0-COMPOSED-GENERATION`). The staged Layer-4 record retains the full resolved definitions in a canonical envelope with a SHA-256 digest of those definitions. The CA4-161 generation fingerprint still hashes the sorted resolver-id and definition-fingerprint pairs. The storage reader checks the envelope field set, archive digest, resolved identity list and manifest reference before returning an `UnvalidatedComposition`.

The archive digest detects changed definition bytes without an updated digest. It is stored beside the data and is not an authenticity signature. A coherent rewrite of the archive and its digest is still possible; bootstrap must restage the definitions against current core versions and compare resolved semantics before activation. The generic storage fixtures for Layer 3/5/6 remain inert round-trip data and do not constitute a valid composed generation.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Exact archive/read succeeds; wrong digest, changed definitions, changed identity with recomputed archive digest, or extra envelope field rejects. |
| Boundary values | Empty semantic generation and two-definition generation; empty/nonempty generation id; zero versus one altered definition. |
| MC/DC | Digest comparison and generation identity comparison independently fail; envelope field-set failure is separate. Writer candidate type/id/generation digest checks remain covered. |
| Property-based | Latest snapshot property over 1–5 stored versions, plus 12 generated definition-order choices; canonical archive and identity stay stable. |
| Mutation | Green baselines; writer 3/3 selected mutants killed; reader 3/3 selected mutants killed by actual pytest failures. |

## Verification

- Focused record/read tests: 22 passed (seed 3145).
- Full V3 suite: 4,581 passed (seed 3145).
- Ruff lint and format, mypy on 250 sources, and `git diff --check` passed.
- No live HA test; no composed generation was activated.
