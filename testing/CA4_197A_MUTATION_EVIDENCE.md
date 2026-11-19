# CA4-197a mutation triage

C-08 applies to changed translation and HA apply selection lines. A full-tree
mutmut baseline failed in the instrumented copy at the unrelated
`test_relocated_sensor_uses_new_stream_and_terminals_old_address` Fusion callback.
The ordinary full V3 gate passed. A clean mutant tree with selection limited to
the affected light/switch, first-start, guard and apply tests passed its baseline
(180 tests); `pyproject.toml` was restored after mutation.

Selected module run: `mutmut run --max-children 2` on
`light_state_translation.*` and `light_apply_service.*`. After new boundary and
malformed-target tests, a targeted rerun of the surviving translation functions
reported 187 killed, 18 survived in translation; apply reported 40 killed, one
survived. Translation survivors: nine message-only; five runtime-no-op `cast`
type changes; three adapter-key changes that still select the same
`safe_direction` variant for both current entries; one `partition` to
`rpartition` change equivalent for a registered one-dot service. The apply
survivor is the same one-dot split equivalence. No behavioral survivor remains
on the changed lines of the two modules.

P-14: translation and permission decisions use accepted/rejected target tables,
independent mismatch cases for the compound validator, delay boundaries,
a generated registered-entry/power property, and mutation. Catalog, reader,
manual ingress and HA apply wiring use focused behavioral tests.
