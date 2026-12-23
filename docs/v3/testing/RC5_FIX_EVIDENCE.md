# RC-5-FIX verification limit

Scoped mutmut selected 64 `_merge_room_diffs` and 10 `reconciliation_phase`
mutants. The baseline in `mutants/` stopped after 584 passing tests, one skipped
test and a failure in `test_role_filtered_queries_take_identity_only_from_ha`:
the copied test still patched the old area-registry import location and could not
import `homeassistant`. No mutant ran and no stats file was produced. The main
suite uses the corrected patch and passed. No mutation claim is made.
