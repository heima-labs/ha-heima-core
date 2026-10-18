# Strict composed-generation bootstrap read

Layer 0 §4.7 requires bootstrap to load the latest durable composition and rebuild all layers through staging. This slice performs the storage read only. `UnvalidatedComposition` is never an active generation, and a row with structurally valid JSON is not proof that its layer definitions satisfy their owning layer contracts. The HA startup owner exposes the stored candidate for later staging; it does not close the process gap or admit readings from it.

## Decision table

| Latest row | Manifest wire/index | Five referenced records | Result |
|---|---|---|---|
| Absent | N/A | N/A | `None`; HA starts with no configuration |
| Present | Exact | Exact canonical records | Detached unvalidated candidate |
| Present | Invalid JSON, duplicate key, extra/missing fields, noncanonical encoding, or index mismatch | Any | Reject startup read |
| Present | Exact | Missing, changed fingerprint, duplicate key, or noncanonical encoding | Reject startup read |

No earlier manifest is used as fallback when the latest is corrupt. A read is inside one explicit SQLite transaction so the manifest and its layer records come from one snapshot.

## Test techniques and results

- **Boundary values:** empty history, one through five committed generations, exactly five layer references, one missing layer, and malformed bytes at both manifest and layer-record boundaries. `tests/v3/storage/test_read_composed_generation.py` exercises these.
- **MC/DC:** `_fields` rejects a non-object with the field set held irrelevant (`[]`) and rejects an object with wrong fields (`{}`). Manifest index mismatch and layer fingerprint mismatch are independently varied with all other fields valid.
- **Property:** Hypothesis generates one through five committed compositions and verifies that the latest read returns the exact manifest and five ordered referenced records. Seed `3145`.
- **Mutation:** `tests/v3/mutation_composed_generation_read.py` makes three targeted changes: permits duplicate keys, permits noncanonical bytes, and ignores index mismatch. All three were killed by the focused tests.
- **HA boundary:** startup reads a persisted candidate on restart without treating it as active, and refuses malformed persisted manifest bytes. A fresh database exposes `None` and keeps its process gap open.

Focused test command: `.venv-v3/bin/python -m pytest -c pytest-v3.ini --hypothesis-seed=3145 -q tests/v3/storage/test_read_composed_generation.py tests/v3/adapters/ha/test_startup.py` — 19 passed. Full V3 suite and static gates are recorded in `WORKING_CONTEXT.md`.
