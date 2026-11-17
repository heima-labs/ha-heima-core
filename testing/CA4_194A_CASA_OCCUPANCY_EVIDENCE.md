# CA4-194a core-generated casa occupancy evidence (2026-11-17)

- Spec: planning `71c0665b`, Layer 2 §2.8.2 and §5.3 (CA4-194, decisions 1–9).
- Code: `runtime/fusion_staging.py` (`_derive_casa_occupancy`, rejection of administrator casa
  rules and the reserved id), `runtime/physical_evidence_formula.py` (casa aggregate shape for the
  generated rule), no-input claim, signature, activation fact and diagnostics in
  `core_household_producer_signatures.py`, `active_cycle_execution.py`,
  `active_cycle_configuration.py`, `registry_impact.py`, `registry_candidate.py`;
  `change_set_preview.py` keeps one `casa_occupancy:casa` resolver.
- Fixtures: administrator casa `occupancy.physical` rules removed from tests, the I3 lab script and
  the panel contract builder (V3-CLEAN-START).
- Tests: `tests/v3/runtime/test_casa_occupancy_generation.py` covers S1–S12, S15, S17, S18 on the
  rule produced by real staging (input order, weights, groups, formula results, default
  Stability); `test_panel_payload_contract.py` covers S16 (guard and Reactions stage and commit with
  no casa rule configured). S13 (edited stability kept) and S14 belong to CA4-194b.
- Gates: `bash scripts/v3_gates.sh CA4-194`: 5,640 V3 tests, Ruff format/check, mypy, economy,
  diff; coverage uncovered only S13, S14.
- Not run: C-08 mutmut on the casa branches (pending). Live lab not run.
- Process note: Codex implemented and stopped twice on real SPEC-GAPs (`d2c1a6bc`, `70da237e`) and
  a third time on its token limit with uncommitted, passing work; Claude completed tests and close.
