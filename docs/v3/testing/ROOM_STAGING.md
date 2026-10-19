# Layer-2 Room candidate staging

Owner: current planning Layer 2 §§2.6–2.7. `Room.floor` and `Room.enclosure` are stored Heima semantics; area names are a staging snapshot used only for reference and presentation-name validation. The candidate is not activated and does not read HA areas during evaluation.

## Decision table

| Area link | Explicit name | Area in HA snapshot | Outcome |
|---|---|---|---|
| Absent | Valid | N/A | Accept independent Room |
| Present | Absent or valid | Present | Accept linked Room |
| Absent | Absent | N/A | Reject |
| Present | Any | Absent | Reject |
| Any | Duplicate Room id, area id or effective name | Any | Reject candidate |

## Five-method evidence

- **Decision tables:** `test_no_area_requires_explicit_name_but_area_can_supply_fallback` and `test_candidate_rejects_duplicate_identity_area_or_effective_name` cover the table.
- **Boundary values:** empty candidate, one/two Rooms, explicit name lengths 64/65 after NFC, blank name, absent HA area, boolean/noninteger floor and invalid enclosure.
- **MC/DC:** area and name presence each independently change acceptance. Duplicate id, linked area and effective name are separately varied while other properties remain valid.
- **Property:** generated unique Room ids stage regardless of order, preserving exact identity and stored records. Seed `3145`.
- **Mutation:** `tests/v3/mutation_room_staging.py` killed three targeted mutants: unknown HA area accepted, duplicate effective name accepted, and boolean floor accepted.

HA area snapshot acquisition, Zone/Topology records, semantic fingerprinting and full Layer-2 generation composition remain separate work. No manifest or process-gap transition is implied.
