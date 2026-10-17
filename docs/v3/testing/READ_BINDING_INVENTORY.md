# Staged Layer-2 read binding inventory

Owning contract: planning Layer 2 §3 and §2.5 at `9b93c16`; Layer 0 §4.4
consumes one explicit current-cycle availability result for every staged
binding. This slice defines the three specified read-path shapes and an
immutable candidate inventory keyed by stable `Sensor.sensor_id`. Multiple
Sensors may read one HA entity while retaining distinct result identities.

The inventory validates primitive nonempty identifiers, exact source tags,
concrete binding types, immutable membership, unique Sensor IDs, and a bounded
generation identity. It revalidates nested bindings at staging so mutated
objects cannot bypass construction checks. It does not assert that the
candidate is active, that every Layer-2 Sensor was supplied, or that any HA
state was read. The current `HAIntakeCollector` therefore remains separate;
the future activation owner and HA adapter must supply active-generation
provenance and a fresh result for every inventory member before closure.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | State/attribute/calendar paths accept their exact source tag; a wrong tag, empty or nontext ID, foreign binding, mutable inventory, or repeated Sensor ID rejects. Same HA entity with distinct Sensor IDs accepts. |
| Boundary value analysis | Empty inventory accepts; one and two Sensor entries distinguish unique from duplicate membership. Generation ID projection accepts one byte below and exactly at 8,192 bytes and rejects one byte above. |
| MC/DC | No compound Boolean decision is introduced. Independent atomic guards distinguish wrong type from empty text, wrong source from valid source, tuple from list, and duplicate from unique Sensor ID. |
| Property-based testing | Thirty generated unique Sensor ID lists, including empty lists, preserve every ID and its count even when every Sensor shares one HA entity; seed 3145. |
| Mutation testing | Four targeted semantic mutants allow duplicate IDs, skip nested validation, accept a mutable list, or drop the final result identity. All are killed by the focused tests. |

Full V3 suite: 2,419 passed with seed 3145. Mutation runner:
`tests/v3/mutation_read_binding_inventory.py`, four of four killed with a
passing isolated baseline. Ruff, format, mypy on 62 sources and diff check
passed. No live HA read or Layer-2 registry activation test ran.
