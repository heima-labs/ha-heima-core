# C1 Calendar Sensor archive decode

Owning contract: planning `1aba40d`, Layer 2 §3.2, §3.3, §4 and §9. The
supported restart path reconstructs a Calendar Sensor's read binding and
keyword classifier through the existing staging functions, then verifies the
whole candidate's archived fingerprint. No calendar event or HA object is
read during archive decoding.

Decision table: valid classifier and calendar read binding accept; incomplete
priority rejects; an archived unit contract rejects; an unsupported binding
rejects through `stage_sensor_input`. The valid case keeps category priority,
value contract and fingerprint. Boundary values include an exact complete
priority and a priority missing one category. MC/DC: the unit rejection is
independently sensitive to `unit_contract` and `expected_unit`; classifier
validation independently checks category coverage and keyword list shape.
The existing calendar classifier property tests cover normalization and
matching; the archive test checks canonical roundtrip and priority.

Three temporary source mutants were killed and restored: reverse priority,
discard keywords, and ignore an archived unit contract. Focused archive tests:
34 passed (8 in combined restage); full V3 suite: 3,823 passed, seed 3145,
with two benign rewrite warnings. Ruff lint/focused format, mypy 192 sources
and diff check passed. No live HA test, push, merge or planning edit.
