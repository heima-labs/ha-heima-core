# I1 consolidation 3 — core channel bindings

Layer 2 §6.1 requires closed, core-owned registries for `channel_kind`,
`observable_state_contract_id`, and `actuation_adapter_id`. It specifies their
admission and bounded-value contracts, but does not enumerate a concrete core
binding catalog or canonical rows. In particular, it does not supply a row that
could replace the first-install `binary` / `binary_state_v1` / `ha_binary_v1`
binding.

Decision for this consolidation: retain `FIRST_START_CORE_CHANNEL_BINDINGS` in
`runtime/change_set_staging.py`. A broader catalog will be introduced when its
production consumer needs it, under P-13/P-16. No production code changed.

Verification: reviewed planning `docs/specs/v3/layer2_registries_spec.md` §6
(especially §6.1). Tests, Ruff, and mypy: not run (documentation-only slice).
Test-only-reachable modules: 115 → 115.
