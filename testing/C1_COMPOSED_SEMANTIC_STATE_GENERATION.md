# C1 composed semantic state generation and CA4-161 identity

Owners: planning Layer 4 §4.1–§4.2, Layer 0 §4.7, Layer 2 staged producer claims. Planning HEAD `c9a4dd8a`, CA4-161 `eeeac8e5`.

The static semantic candidate now resolves each supported kind's current core integer version, computes RFC-8785/SHA-256 execution and definition fingerprints, and computes the sorted Layer-4 generation fingerprint. Definitions no longer choose an implementation version. Enabled state claims use their own resolved execution fingerprint as `FactSource.configuration_fingerprint`; the manifest must carry the computed generation fingerprint. A versioned exact indirect route enters the execution payload when installed. The limited casa/room stagers reject `previous_cycle` slots, while the canonical fingerprint input retains the flag for future kinds that allow one. No upstream producer fingerprint is nested into a resolver fingerprint.

The composed state assembly verifies the exact union of Layer-2 fixed/variable registrations and Layer-4 fixed registrations on one manifest and prepares fenced ports. The Layer-4 impact projection uses the already validated exact Layer-2 input bindings and their value contracts; missing claims break, execution changes are semantic-only. This block stages only: it does not durably commit a manifest, activate a generation, evaluate a resolver, or perform bootstrap code-upgrade invalidation.

## Five-method evidence

- **Decision tables:** supported casa/room/activity kinds with valid exact inputs stage; unknown kind, wrong scope, missing/wrong contract, duplicate id or claim reject; disabled definitions contribute no state claim. Complete lower registrations assemble; missing, extra, duplicate, or cross-layer registrations reject. Impact rows cover unchanged, missing, and semantic-change sources independently.
- **Boundary value analysis:** empty semantic generation still requires every Layer-2 claim; core version absent/zero/boolean/text rejects and positive versions resolve; signal contract version absent/zero/boolean/text rejects; two versions produce distinct fingerprints. Manifest mismatch, empty/duplicate resolver ids, and exact slot changes are exercised.
- **MC/DC:** core-version type and positivity each independently reject; registration count and claim-set equality independently reject; impact's heat-source presence and physical semantic change are independently toggled by generated cases. `previous_cycle` is rejected by each currently supported static kind, so it cannot silently enter a resolver whose schema disallows it.
- **Property-based:** generated permutations preserve sorted resolver/generation identity and composed claim inventory; generated independent heat-source removal and physical-fingerprint changes preserve the expected impact classification (Hypothesis seed 3145).
- **Mutation:** targeted isolated scripts kill 6 resolver-fingerprint mutants (kind version, exact binding, previous-cycle selection, signal contract version, enabled, canonical order), 2 semantic impact mutants, 3 composed-assembly mutants, 6 semantic generation mutants, 5 casa-definition mutants, 4 room-definition mutants, 8 activity-definition mutants, 4 static-candidate mutants, and 4 exact-signal-route mutants. The candidate mutation that removed the explicit LocationKey survived only because current valid casa/room definitions bind exact same-scope input facts, which already encode that location; it is equivalent for this supported subset and was removed from the targeted set. Zone scope needs a separate membership-resolving stager and is explicitly rejected here.

## Verification

- Focused semantic tests: 85 passed before the final signal-version and previous-cycle additions; final count is covered by the full suite below.
- Full V3 suite: 4,547 passed, seed 3145 (`.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q`).
- Repo-wide Ruff lint and format checks: passed (660 Python files formatted). Repo-wide mypy: passed on 249 sources. `git diff --check`: passed. A one-line pre-existing format drift in the relevant static-candidate mutation script was corrected in this slice.
- No live Home Assistant test; no activation or bootstrap test exists for this staging-only block.

## Remaining C1 boundary

The present static candidate supports only the initial exact casa/room state resolver subset and its core indirect routes. Full CA4-161 acceptance still requires explicit signal-slot definitions, zone-membership resolution, a resolver kind whose schema allows `previous_cycle` and parameters, plus bootstrap restaging, impact propagation and invalidation diagnostics. These are recorded as future C1 work, not claimed as implemented here.
