# C1 candidate Sensor unit snapshot

Owning contract: planning `1aba40d`, Layer 2 §3.3 and §9. A prepared numeric
state Sensor is now checked again against `RegistryHASnapshot.sensor_state_units`
when the whole Layer-2 candidate is staged. The restart path passes that same
snapshot to its quantitative decoder. The snapshot contains primitive unit
strings keyed by HA entity ID; attribute Sensor units remain developer-declared
and are not compared with their enclosing entity's metadata.

Decision table: exact state unit accepts; absent or different unit rejects;
attribute authority accepts without a state unit; Mapping/Calendar Sensors do
not require unit entries. Boundary cases are absent, exact and changed unit
strings. MC/DC: the candidate check independently varies whether a unit
contract exists and whether its authority is HA state metadata; for state
authority, absent and mismatched values independently fail the equality
check. The quantitative decoder's existing Hypothesis bucket-threshold
roundtrip and the mixed inventory order property continue to pass.

Three temporary source mutants were killed and restored: bypass candidate
unit comparison, bypass the state-authority filter, and supply an empty unit
map on restart. Focused candidate/restart tests: 42 passed; full V3 suite:
3,825 passed, seed 3145, with two benign rewrite warnings. Ruff lint/focused
format, mypy 192 sources and diff check passed. No live HA test, push, merge
or planning edit. The HA bootstrap adapter still needs to collect this map
from current state metadata before calling candidate staging or restart.
