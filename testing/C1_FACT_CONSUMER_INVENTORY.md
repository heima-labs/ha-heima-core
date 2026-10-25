# C1 exact fact-consumer inventory aggregation

Planning `aa8ed5b` was clean and read only. Layer 0 §4.7 owns the composed
impact record and Layer 1 §3 owns fact value contracts. This pure slice accepts
already declared exact fact bindings and active/candidate producer signatures.
It resolves each source through the existing classifier, combines affected
sources into one entry per consumer, lets `breaking` dominate `semantic_only`,
and orders consumers and causes canonically. Repeated exact source bindings and
missing or inconsistent active producers reject. It does not enumerate any
Layer-3–7 declarations or resolve static core producers.

Regression first: the focused test failed at import because the inventory
module did not exist. Decision table: unchanged sources yield no entry; one
missing source yields breaking; one semantic change yields semantic-only; a
contract change plus another semantic change yields one breaking entry with
both causes. Distinct consumers sort by layer/id, while a repeated exact
binding rejects. Boundaries: zero, one and two sources; zero, one and two
affected causes; absent active signature and active contract mismatch.
MC/DC: no compound Boolean decision is introduced; each input gate is atomic,
and the `any` breaking classification is exercised with zero and one breaking
source while retaining a semantic source. A seeded Hypothesis property varies
consumer ids and input permutation, asserting the same canonical entries and
one semantic entry per changed consumer. Three temporary source mutants were
killed by the focused tests: duplicate-source check removed, breaking
dominance reversed, and consumer order reversed. Each mutation was restored.

Focused: 8 passed. Parent integration ran the combined full V3 suite: 3,887
passed with Hypothesis seed 3145. Ruff lint/focused format and mypy 196
sources passed. Live HA tests were not run. No planning edit, push or merge.
