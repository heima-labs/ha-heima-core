# DIAG-3b2 mutation scope

The first two mutmut baseline attempts with the full `tests/v3` selection stopped
at `test_recovery_baseline_waits_for_space_without_new_queue_loss`: it observed
five baseline seed rows instead of one inside `mutants/`. The same test passed
alone in that tree, and the workspace full gate passed. The verified mutmut run
selected the two changed diagnostics test modules; it exercised all mutants in
`read_durable_diagnostics` and the three new section builders.

The sole non-message survivor changes `ages.setdefault(row.kind, None)` to
`ages.setdefault(row.kind)`. Python supplies the same `None` default, so the
outputs are identical. The two storage and eight diagnostics message-only
survivors do not change the returned diagnostics values.
