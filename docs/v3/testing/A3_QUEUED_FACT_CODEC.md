# A3 — canonical queued-fact decoder, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.0–4.4 and Layer 1 §3/§4.
Historical records retain complete `HouseFact` provenance and append order.
Layer 1 admits named frozen dataclass values, whose JSON bytes alone do not
carry the Python class identity. The owning staged producer/consumer supplies
one explicit decoder for the fact type before a durable record is returned.

`decode_queued_fact` rejects duplicate JSON keys, noncanonical bytes, wrong
envelope fields, invalid Location/source/provenance/instant, invalid evidence,
and a decoder whose output changes the exact stored bytes. It constructs a
fresh validated `HouseFact` and returns the original `AppendOrder`. The
caller is responsible for choosing the correct decoder from its staged
generation; this function cannot infer a frozen dataclass class from JSON.

| Technique | Evidence |
|---|---|
| Decision table | Primitive versus named frozen value; user provenance; exact versus missing fields; valid/invalid canonical JSON; unchanged/changed decoded value. |
| Boundary values | Append ordinal zero rejected; exact valid ordinal retained; duplicate key and one whitespace change rejected; explicit boolean test mode required. |
| MC/DC | Input type, callable decoder and boolean mode are independent gates. Exact field sets and re-encoded byte equality independently reject malformed records; tests vary each with otherwise valid data. |
| Property | Hypothesis seed 3145 generates primitive bool/int mapping values; decode and re-encode retain identical bytes and original time. |
| Mutation | `mutation_queued_fact_codec.py` killed 3/3 selected non-equivalent mutants: changed correlation id, skipped value decoder, accepted changed value. A trial removal of the early canonical-byte comparison survived because final re-encoding independently rejects the same noncanonical input; the redundancy is intentional defense in depth. |

Focused suite: 9 passed. No SQLite record query is implemented by this
codec alone. Full V3: 2,923 passed (seed 3145); mypy 86 sources, Ruff
lint/format and diff check passed.
