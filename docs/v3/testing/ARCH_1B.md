# ARCH-1b evidence notes

- The B fixture for CA4-200/S6 uses `ha_area_id="living"`: codec B rejects the old
  `None` value at read time. A missing HA area still drops the Room and its
  dependents at bootstrap. The Fusion diagnostic is `conflict` in this path;
  CA4-200/S6 specifies a diagnostic and invalidation, not that code.
- Each defaults kind has a fixed object id. The shared frame's strict unique
  `(object_kind, object_id)` rule makes a second defaults object impossible after
  the Layer-2 id check. The reader explicitly requires one guest defaults object.
- The surviving `cast(None, layer2_input(...))` mutant changes typing only; Python
  executes the same expression. Other final survivors change messages only.
- MC/DC rows: `test_arch_unit_selection_mcdc`,
  `test_arch_layer2_execution_map_mcdc`,
  `test_arch_layer2_restage_compare_mcdc`; the writer id and digest cases are in
  `test_layer2_core_execution_archive.py`.
