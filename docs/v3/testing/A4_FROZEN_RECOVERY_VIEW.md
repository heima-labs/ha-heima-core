# A4 frozen Recovery view — 2026-10-22

Planning `0ca57a3` Layer 0 §7.4 and §13. The typed
`RecoveryFacetBaseline`, `RecoveryTargetSnapshot` and `FrozenRecoveryView`
contracts validate the copied target shape, exact per-facet authority
anchor, canonical JSON value, canonical channel/facet order and SHA-256
fingerprint. `RecoveryCycleOwner.capture_at_barrier` classifies the cycle
at its `CycleInputBarrier` and freezes one read-only view. The caller
supplies only snapshots that passed current generation and authority
filtering; the view exposes them only in a normal, pending power episode.

The first test failed on the absent view module. Decision cases: startup,
power, degraded, settling and ordinary normal produce an explicit empty
baseline tuple; normal with a pending episode exposes supplied eligible
targets. Changing a target changes the fingerprint; a later intake cannot
mutate the earlier view. The tests reject duplicate channels, out-of-order
facets, malformed/noncanonical facet JSON, a missing or mixed authority
anchor and a mismatched fingerprint. The ready flag and state/episode
conditions are independently varied for MC/DC. Hypothesis varies boolean
facet values and checks distinct view identities. Four selected mutations
were killed: bypassing the eligibility gate, omitting targets from the
fingerprint, accepting noncanonical values and accepting duplicate channels.

Focused: 30 passed. Full V3: 3,205 passed with `PYTHONHASHSEED=3145` and
`--hypothesis-seed=3145`. Mypy: 122 sources passed. Ruff lint/format and
`git diff --check` passed. The target codec, saved snapshots, current
authority filter, Layer-4 transport and HA cycle runner wiring are not
implemented by this block; no live HA test is claimed.
