# Layer-2 calendar interpretation

Owner: current planning Layer 2 §4 and acceptance criteria §7. This slice stages an immutable keyword vocabulary, classifies finite text tuples by NFKC, casefold and collapsed whitespace, and interprets only the `CalendarWindow`s delivered from Layer 0's `active_now` extraction. No HA query, future-event selection, Sensor generation activation or HouseFact construction occurs here.

## Decision table

| Staged vocabulary | Active input | Expected result |
|---|---|---|
| Complete priority and nonempty keywords | One or more category matches | Earliest matching category in priority order; available |
| Complete priority and nonempty keywords | No match or empty window tuple | No value; unavailable without diagnostic |
| Empty vocabulary and priority | Any valid windows | No value; unavailable |
| Incomplete, duplicate or extraneous priority; empty list or normalized keyword | Any | Reject at staging |
| Valid vocabulary | Invalid runtime tuple/window shape | Unavailable with input diagnostic |

## Five-method evidence

- **Decision tables:** `test_calendar_uses_only_supplied_active_windows_and_priority_across_events`, `test_staging_rejects_incomplete_or_unsafe_vocabulary`, and `test_invalid_runtime_calendar_input_is_unavailable_with_diagnostic` cover the rows above.
- **Boundary values:** empty vocabulary, one configured category, two overlapping categories, zero/one/two active windows, empty and mixed keyword lists, whitespace-only keyword, and category just beyond Layer-1's 8 KiB value cap.
- **MC/DC:** independent conditions in the priority check are exercised with a missing entry (length changes, no duplicate) and a duplicate entry (same length, duplicate changes). The runtime input check is exercised with a list of valid windows and a tuple containing a wrong element, against a valid tuple.
- **Property:** Hypothesis generates zero through twelve texts and checks that priority is stable under event reordering. Seed `3145`.
- **Mutation:** `tests/v3/mutation_calendar_interpretation.py` killed three targeted mutants: no NFKC, reversed priority, and accepting an empty normalized keyword.

The HA binding adapter test passes the current `CalendarWindow` tuple through its interpretation port and verifies the state registry is not queried. It does not prove the Layer-0 extraction or a complete active Sensor generation.
