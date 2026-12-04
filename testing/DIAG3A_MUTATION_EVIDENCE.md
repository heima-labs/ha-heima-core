# DIAG-3a mutation evidence

Focused mutmut scope: `diagnostics.x__bound_lists*` and
`diagnostics.x_build_diagnostics*`, with the diagnostics and storage reader
tests selected in the runner. The full-suite baseline failed in an unrelated
`test_active_cycle.py` case; the focused baseline passed. The runner's config
was restored after each run.

Initial focused run: 209 killed, 23 survived, 5 timed out. New exact-byte,
builder-level and empty-list tests killed four survivors in targeted reruns.
The 19 remaining survivors have no output effect:

- 4, 8, 17 and builder 90 change only `typing.cast` arguments, which do not
  run at runtime.
- 62, 64, 66, 68 and 73 change key spelling in temporary objects used only
  for byte counting; each replacement has the same UTF-8 byte length.
- 88, 90, 91, 116, 118 and 121 alter `max` defaults when the iterables are
  always nonempty: the four section keys exist, and each cost list starts at 0.
- 2 and 36 change equality at an exact cap. A full file at the cap is already
  returned unchanged; an empty-list baseline at the cap cannot accept a
  positive-cost record. The result is the same.
- 86 starts the share search at 1 instead of 0; a zero share can only keep
  zero records here. 97 uses another upper midpoint in the integer binary
  search and reaches the same maximum feasible share.

The five timeouts are mutations of the share search that fail to terminate.
The SQL reader and runtime dispatch are data selection and plumbing, exempt
under C-05/C-08.
