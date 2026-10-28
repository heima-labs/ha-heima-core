# C1 Layer-2/4 archive restaging pair — 2026-10-28

## Contract and scope

Planning `c9a4dd8a`, Layer 0 §4.7 and Layer 4 §§4.1–4.2 (CA4-161). `restage_layer2_layer4_pair` takes two genuine stored layer records. It first validates/decodes and restages Layer 2 against the current HA snapshot and core bindings, then restages Layer 4 against that exact Layer-2 candidate and current resolver/signal versions. It returns the two candidates and changed resolver ids. No Layer-3/5/6 records, composed manifest, invalidation transaction or active pointer are created here.

## Five-method evidence

| Method | Cases |
|---|---|
| Decision table | Identical records → identical identities; core kind upgrade → one resolver changed; signal contract upgrade → routed resolver changed with new route version; missing lower claim or corrupt lower record → reject. |
| Boundary values | Zero versus one changed resolver; one versus two semantic definitions; absent lower claim versus exact lower claim. |
| MC/DC | Lower archive integrity, lower claim resolution, core version and indirect signal version independently determine success or impact. |
| Property-based | Eight generated definition-order choices preserve the canonical semantic generation identity (seed 3145). |
| Mutation | Green baseline and 2/2 selected mutants killed by pytest failures: ignore current core version and ignore current signal contracts. The signal test also checks the routed version so removal cannot masquerade as a version upgrade. |

## Verification

- Focused pair tests: 6 passed (seed 3145).
- Full V3 suite: 4,612 passed (seed 3145).
- Ruff lint/format, mypy on 254 sources and `git diff --check` passed.
- No live HA test or active composed generation.
