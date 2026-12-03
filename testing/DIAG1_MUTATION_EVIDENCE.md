# DIAG-1 mutation scope

The first mutmut baseline over `tests/v3` failed in the copied tree at
`test_recovery_baseline_waits_for_space_without_new_queue_loss`:
`state_baseline_seeds_v1` counted 5 instead of 1. The source full suite passed.
The completed run selected the diagnostics, Info and HA setup tests, with refreshed
copies of the changed tests and the new HA diagnostics module.

`mutmut run` selected the new diagnostics adapter, shared `build_versions`, and
the degradation accessor. Triage: diagnostics 147 killed, 7 survived;
`build_versions` 88 killed, 0 survived. The property accessor had no generated
mutants. Of the 7 diagnostics survivors, 4 alter only exception messages,
1 alters a runtime-no-op `cast` annotation, and 2 change the builder's unused
default `window` value. DIAG-1 validates the websocket window but has no
windowed sections or window field; both default variants produce the same file.
