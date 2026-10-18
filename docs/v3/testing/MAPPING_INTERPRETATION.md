# Layer-2 MappingInterpretation

Owning contract: planning Layer 2 §2.3 and §4 at `9b93c16`, with Layer 1 §3
value validation. `stage_mapping_interpretation` validates every configured
output through the existing `freeze_house_fact_value` contract and stores a
detached immutable lookup. The only runtime lookup is an exact raw string
match. A mapped value wins over the fallback. `NO_DEFAULT` means an unmapped
input is unavailable; an explicit default of `None` is a real available
`HouseFact.value`. A non-string raw input produces unavailable plus a typed
`invalid_raw_type` diagnostic marker, without string coercion or a thrown
cycle error.

The result carries a `PreparedPayload` rather than assembling a `HouseFact`:
Sensor provenance, confidence, `when`, append order, and diagnostic delivery
still belong to their later owners. The existing HA binding reader can use
`decode(raw).available`, but a staged interpretation registry has not yet
connected this mechanism to every Sensor. Numeric, bucket and calendar
interpretations remain absent; no complete Layer-2 cycle is claimed.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Mapped string returns its configured value even with a default; unmapped string uses an explicit fallback or becomes unavailable under `NO_DEFAULT`; non-string raw input is unavailable with a type diagnostic regardless of fallback. |
| Boundary value analysis | Empty map with/without fallback; `default=None` versus `NO_DEFAULT`; static value one byte below, exactly at, and one byte above the 8,192-byte Layer-1 payload limit. |
| MC/DC | No compound Boolean decision is introduced. Raw type, exact-key presence, and sentinel identity independently select the three runtime outcomes; tests change each while the other relevant conditions remain fixed. |
| Property-based testing | Thirty generated finite maps preserve every exact key and Boolean output; one guaranteed absent key remains unavailable. Seed 3145. |
| Mutation testing | Seven targeted mutants remove raw type protection/diagnosis, exact-key precedence, the sentinel distinction, static value validation or mapping immutability. All are killed. |

Full V3 suite: 2,451 passed with seed 3145. Isolated mutation runner:
`tests/v3/mutation_mapping_interpretation.py`, seven of seven killed with a
passing baseline. Ruff, format, mypy on 65 sources and diff check passed. No
live HA or full Sensor evaluation test ran.
