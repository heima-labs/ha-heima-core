"""Read windowed diagnostics facts from committed cycle batches."""

import json
from sqlite3 import Connection

from ..contracts.instants import EvidenceInstant

WINDOWED_SECTIONS = ("decisions", "apply_outcomes", "holds", "runtime_errors")


def read_diagnostics_records(
    connection: Connection, start: EvidenceInstant, end: EvidenceInstant
) -> dict[str, list[dict[str, object]]]:
    """Return stored fact objects in time order, without a retention coverage claim."""
    records: dict[str, list[dict[str, object]]] = {name: [] for name in WINDOWED_SECTIONS}
    cursor = connection.execute(
        """SELECT f.kind, json_extract(f.fact_bytes, '$.fact.fact_type'),
                  json_extract(f.fact_bytes, '$.fact')
           FROM cycle_facts_v1 AS f JOIN cycle_commit_markers_v1 AS m
             ON m.run_id = f.run_id AND m.cycle_id = f.cycle_id
           WHERE json_extract(f.fact_bytes, '$.fact.when') BETWEEN ? AND ?
             AND ((f.kind = 'state' AND
                   substr(json_extract(f.fact_bytes, '$.fact.fact_type'), 1, 18)
                     = 'reaction.decision.' AND
                   length(json_extract(f.fact_bytes, '$.fact.fact_type')) > 18)
               OR (f.kind = 'event' AND
                   json_extract(f.fact_bytes, '$.fact.fact_type') IN
                     ('actuator.apply_outcome', 'manual_hold.lifecycle', 'system.health')))
           ORDER BY json_extract(f.fact_bytes, '$.fact.when'),
                    f.cycle_id, f.ordinal, f.run_id""",
        (start, end),
    )
    try:
        for kind, fact_type, fact_json in cursor:
            if kind == "state":
                name = "decisions"
            else:
                name = {
                    "actuator.apply_outcome": "apply_outcomes",
                    "manual_hold.lifecycle": "holds",
                    "system.health": "runtime_errors",
                }[fact_type]
            records[name].append(json.loads(fact_json))
    finally:
        cursor.close()
    return records
