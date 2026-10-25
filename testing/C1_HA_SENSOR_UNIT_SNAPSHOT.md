# C1 HA Sensor unit snapshot adapter

Owning contract: planning `1aba40d`, Layer 2 §3.3 and §9. This HA boundary
collects the current `unit_of_measurement` from state-authority quantitative
Sensors and returns an immutable map keyed by entity ID. It checks metadata
even when the HA state text is `unknown`, deduplicates entity reads, and leaves
missing or non-string units absent for candidate staging to reject. Attribute
unit contracts and nonquantitative Sensors do not cause HA reads.

Decision table: valid string metadata is copied; missing state, absent unit or
non-string unit is omitted; malformed `attributes` rejects; attribute-only and
Mapping Sensors are skipped. Boundary cases include no state, an empty string
(copied for downstream mismatch), a valid unit, and a non-string value. MC/DC:
unit-contract presence and `ha_state_metadata` authority independently select
a read; state presence and unit type independently determine whether a map
entry is present. Hypothesis checks verbatim copying of generated primitive
unit strings. Three temporary source mutants were killed and restored:
read attribute-authority entities, accept a non-string unit, and duplicate
each HA lookup.

Focused 8 and full V3 3,833 passed, seed 3145, with two benign rewrite
warnings. Ruff lint/focused format, mypy 193 sources and diff check passed.
No live HA test, push, merge or planning edit. A composition/bootstrap owner
must still call this adapter and pass its result in `RegistryHASnapshot`.
