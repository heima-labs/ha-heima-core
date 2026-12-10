# GOAL-2 mutation limit

C-08 mutmut was not run. Existing `mutants/**/*.meta` keys count 217 for
`decode_layer2_context_definitions`, 189 for `read_layer2_definition_archive`,
475 for `decode_change_set`, and 1,163 for `decode_successor_change_set`.
The selected functions therefore exceed the approximately 300-mutant limit
even before the other changed archive decode functions are included.

C-09(a) parametrized MC/DC rows:

- `test_required_field_mcdc`: default presence and nullable status.
- `test_successor_kind_gate_mcdc`: object-id type and supported kind.
- `test_definition_field_set_mcdc`: field-map type, required fields and unknown fields.

The full gate passed with 6,388 tests and two skips. This count is from saved
mutation metadata, so it is a selection-size bound rather than a mutation result.
