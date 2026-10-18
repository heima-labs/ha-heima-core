# Layer-2 quantitative interpretation

Owner: current planning Layer 2 §§2.4, 3.3, 4 and acceptance criteria §7. This slice implements strict numeric parsing, a frozen core unit-conversion registry, exact-pair contract staging, numeric output and total ordered buckets. It deliberately does not stage a full Sensor: source-unit authority versus HA metadata or attribute paths, `numeric_bounds`, typed downstream bindings, source age and FactSource remain the Sensor generation's responsibility.

## Decision table

| Raw input | Unit contract | Converted number | Result |
|---|---|---|---|
| Strict finite number/ASCII decimal | Exact same unit, no converter | Finite | Numeric float or bucket label, available |
| Strict finite number/ASCII decimal | Exact registered source/canonical pair | Finite | Converted numeric float or bucket label, available |
| Invalid raw shape or non-finite value | Any staged contract | N/A | Unavailable, `invalid_numeric_input` |
| Valid raw | Any staged contract | Non-finite, boolean, or converter error | Unavailable, `invalid_converted_number` |
| Any | Unknown unit, implicit/wrong converter, malformed buckets | N/A | Reject at staging |

`Bucket.upper_bound` is inclusive. The last `None` bound covers every finite value above prior bounds; an empty tuple, repeated/decreasing bound or nonterminal `None` is rejected.

## Five-method evidence

- **Decision tables:** parser, conversion, bucket, and invalid-input tests cover every row above.
- **Boundary values:** zero, signed decimals, `.5`, exponent forms, just below/at/above a bucket threshold, open top, empty/one/multiple buckets, equal/decreasing bounds, unknown unit, and numeric overflow to infinity.
- **MC/DC:** the parser's input-type/decimal-match alternatives are varied independently; the exact conversion test exercises absent ref and wrong pair with the other condition held valid. Bucket selection exercises `None` top and both sides of the inclusive threshold.
- **Property:** Hypothesis generates finite binary32 floats; identity normalization remains available and exactly one of two total buckets is selected. Seed `3145`.
- **Mutation:** `tests/v3/mutation_numeric_interpretation.py` killed three targeted mutants: partial decimal acceptance, wrong unit-pair acceptance, and exclusive threshold comparison.

The registry builder is a core bootstrap API, not an administrator configuration surface. Callback purity and bounded execution remain code-review obligations under Layer 2 §2.2. No HA cycle, Layer-2 generation or manifest activation is claimed by these tests.
