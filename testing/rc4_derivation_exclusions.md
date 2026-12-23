# RC-4 exclusion evidence

- `bash scripts/v3_gates.sh CA4-254`: 6,777 passed, 2 skipped; Ruff, mypy,
  code economy and diff check passed. Coverage is informational: S3 belongs
  to earlier work, S7/S10 to CA4-256, S13 to RC-5, S17 to §7 restore.
- `npm test`: 387 passed. `npm run build` rebuilt the tracked bundle.
- C-08: scoped `decode_layer2_inventory._decode_derivation_exclusions` and
  `layer2_definition_archive.read_layer2_definition_archive`; seven actionable
  survivors from the changed lines were killed by archive boundary tests on
  the one targeted rerun. `decode_successor_change_set` already has over 1,500
  mutants, above the C-08 limit; its typed staging errors and hold decision
  are covered by focused scenario tests.
- Automatic approval review rejected `rm -f mutants/mutmut-stats.json`, even
  with escalation. The mutation run completed with the existing stats file.
- E2E was not run by the explicit slice instruction.
