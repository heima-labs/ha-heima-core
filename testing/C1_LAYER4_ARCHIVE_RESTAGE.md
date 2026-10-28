# C1 Layer-4 archive restage — 2026-10-28

## Contract and scope

Planning `c9a4dd8a`, Layer 4 §§4.1–4.2 and §10 (CA4-161) plus Layer 0 §4.7. `restage_layer4_archive` decodes the persisted Layer-4 definitions into exact typed `Location`, binding and resolver values, verifies the archive envelope, and passes those definitions through the current static semantic stager with an already validated Layer-2 candidate, current core versions and current indirect signal contracts. It returns a staged candidate and the resolver ids whose definition fingerprints changed. It does not install an active generation, classify downstream consumers or create the code-upgrade manifest.

The supported stagers currently reject zone scope, signal slots, previous-cycle and parameter-bearing kinds outside their fixed schemas. An invalid or removed lower input, absent core kind or incompatible new validator prevents restaging. The archived resolved metadata is type-checked before comparison. A coherent intentional rewrite of the archive and digest is not authenticated by this record; the current stager is the semantic gate.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Identical restage → no change; resolver kind version or routed signal contract version change → affected id; missing Layer-2 input or core kind → reject; malformed metadata or digest → reject. |
| Boundary values | Zero, one and two definitions; empty versus missing core kind; version 1 versus 2. |
| MC/DC | Independent archive verification, metadata validation, current core version resolution, lower-input validation and fingerprint comparison are exercised. |
| Property-based | Eight generated definition-order choices preserve canonical staged identity (seed 3145). |
| Mutation | Green baseline and 3/3 targeted mutants killed by pytest failures: skip archive verification, lose upgrade impact, discard archived definitions. |

## Verification

- Focused restage tests: 9 passed (seed 3145).
- Full V3 suite: 4,590 passed (seed 3145).
- Ruff lint/format, mypy on 251 sources and `git diff --check` passed.
- No live HA test; this restager is not wired to bootstrap activation.
