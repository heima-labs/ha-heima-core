# HA in-memory binding reader

Owning contracts: planning Layer 2 §3.1–3.2 and Layer 0 §4.4 at `9b93c16`.
`HABindingReader` accepts a port shaped like HA's in-memory State registry.
It calls `get(entity_id)` for each staged Sensor. A state binding hands the
primary state string to Layer-2 interpretation; an attribute binding hands
only its declared attribute. Missing entities, `unknown`/`unavailable` states,
and missing attributes return explicit `available=False` without invoking
interpretation. A present attribute with value `None` remains present and is
left for interpretation to judge.

Calendar bindings require a separate synchronous `active_now` extraction port
from Layer 0's ready pre-DAG view. Without the port, reading aborts and cannot
seal an intake. A failed extraction returns `available=False`; a successful
empty window tuple still runs calendar interpretation, which may return false.
The adapter does no network fetch, service call or disk read.

This slice uses structural ports because the dedicated V3 test environment
does not contain Home Assistant. The tests use fake in-memory State objects;
they do not verify the real HA class or a ready calendar cache. The supplied
interpretation callback and calendar port are still unimplemented owners.
`collect_active_intake` can call `reader.read_sensor`, but source health,
active composed-generation lease, interpretation registration and real
calendar extraction must be connected before its evidence can close a gap.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Present state/attribute runs interpretation; absent entity, `unknown`/`unavailable`, or missing attribute skips it and returns false; calendar port absent aborts, failed extraction returns false, empty successful extraction runs interpretation. |
| Boundary value analysis | Present attribute `None` differs from absent attribute; zero calendar windows differ from failed extraction; one and repeated reads of the same entity perform separate registry lookups. |
| MC/DC | No compound Boolean decision is introduced. Entity absence, unreadable state, attribute membership, calendar-port presence, extraction success and interpretation availability independently change the outcome in focused cases. |
| Property-based testing | Twenty-five generated non-sentinel state strings are passed unchanged to interpretation, with one registry lookup per generated case; seed 3145. |
| Mutation testing | Six targeted mutants trust unavailable state/missing attribute, substitute the state for an attribute, assume a calendar port, treat failed calendar extraction as success, or ignore interpretation's false result. All are killed. |

Full V3 suite: 2,439 passed with seed 3145. Isolated mutation runner:
`tests/v3/mutation_ha_binding_reader.py`, six of six killed with a passing
baseline. Ruff, format, mypy on 64 sources and diff check passed. No real HA
integration or live HA test ran.
