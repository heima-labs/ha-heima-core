# C1 CA4-153 FactValueContract — 2026-10-24

Contract: planning `668c43d`, Layer 1 §3 and Layer 2 §§2.3/9. A frozen
`FactValueContract` records `boolean`, `categorical` with one nonempty closed,
unique, canonical string vocabulary, or `numeric` with one canonical unit
(`"1"` is a valid dimensionless unit). Fields for other kinds reject. No
runtime `HouseFact` field or evaluation-path lookup was added.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Three valid kinds; boolean with vocabulary/unit, categorical with unit/empty/duplicate/out-of-order vocabulary, and numeric without unit or with vocabulary reject. |
| Boundaries | One category versus zero; one dimensionless unit versus empty; duplicate and reversed two-item vocabularies. |
| MC/DC | Boolean's vocabulary and unit each independently reject; numeric's absent unit and present vocabulary each independently reject. |
| Property | Hypothesis generates nonempty string sets and confirms the canonical unique ordering constructs a valid contract. |
| Mutation | Removing boolean-field, categorical-order and numeric-unit guards each failed focused tests. |

Focused tests: 11 passed. Full V3 suite: 3,752 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint/focused format and mypy 186 sources
passed; diff check passed. Repository-wide format still reports the same two
pre-existing Fusion files. No Formula staging integration or live HA test is
claimed in this block.

Open specification question: `MappingInterpretation` permits non-string,
non-boolean `EvidenceValue` (including explicit `None`), while CA4-153's
categorical vocabulary contains only strings. Clarification requested before
deriving that class of Sensor contracts.
