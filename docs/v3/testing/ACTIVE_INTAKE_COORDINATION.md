# Active read inventory intake coordination

Owning contracts: planning Layer 0 §4.4/§4.7 and Layer 2 §2.5/§3 at `9b93c16`.
`collect_active_intake` takes the current Layer-2 read inventory from the
composed-generation owner, obtains one result for every staged Sensor, checks
HA source health before and after those reads, then rejects a visible inventory
pointer change before sealing the existing `HAIntakeCollector`. A missing or
unreadable individual Sensor can return `available=False` and still count as an
explicit current-cycle result. A replacement snapshot with the same generation
ID is rejected; identity matters because membership could have changed.

The supplied ports remain trust boundaries. This function does not own the
durable composed manifest or an atomic cycle lease, and it cannot verify that
`read_sensor` actually fetched HA's current in-memory state, ran Layer-2
interpretation, or correctly reports source health. It detects visible swaps,
not a swap after its final check. The real activation owner must hold its
cycle view, and the HA adapter must implement those ports before this evidence
is allowed to close a process or global gap.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Healthy stable inventory with all results seals; one unavailable Sensor still seals; source unhealthy before/after rejects; a nonboolean result rejects; a changed pointer rejects, including equal generation text. |
| Boundary value analysis | Zero members still checks health and pointer; one member is read once; two Sensors on one entity receive two results; the fence checks after the final read and health sample. |
| MC/DC | No compound Boolean decision remains: each port, health sample, concrete inventory, and pointer guard is independent. Tests independently turn each port invalid, each health sample false, one result invalid, or only the pointer different. |
| Property-based testing | Twenty-five generated unique Sensor-result maps verify every active member is read exactly once and the final count equals the inventory, seed 3145. |
| Mutation testing | Five semantic mutants skip start health, end health, the generation fence or final Sensor, or force an unavailable result to available. All are killed by the focused tests. |

Full V3 suite: 2,429 passed with seed 3145. Isolated mutation runner:
`tests/v3/mutation_active_intake.py`, five of five killed with a passing
baseline. Ruff, format, mypy on 63 sources and diff check passed. No real HA
state read, calendar extraction, composed-generation activation or live HA
test ran.
