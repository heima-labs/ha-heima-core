# P-12 contracts classification — 2026-10-28

The `contracts/` slice removed 73 explicit `TypeError` guards and 176 pytest cases
that existed only to reject wrongly typed internal arguments. One JSON boundary
check was added when `_identifier` became a semantic, typed helper. The code-economy
guard metric fell from 790 to 663; the no-production-importer count stayed 41.

| Kept explicit `TypeError` guards | Count | Reason |
| --- | ---: | --- |
| Private constructors | 4 | F-01 approved entry points |
| Frozen collections | 2 | F-03 construction and immutability |
| Numeric and availability values | 4 | F-04 numeric domain and fact provenance value contract |
| `HouseFact.value` vocabulary | 1 | Fact value contract |
| Decoded Location JSON | 2 | Storage/JSON trust boundary |
| Canonical instant parser | 1 | Shared validator used by untyped storage reads/codecs |

Attempting to type `parse_instant` and `validate_instant` as `str` produced eight
mypy errors in storage readers/codecs and runtime state acceptance. Their input
is genuinely untyped at that boundary, so the parser check was restored in pass D.
Semantic `ValueError` checks for membership, range, cardinality and canonical
encoding remain.
