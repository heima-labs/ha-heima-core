# C1 CA4-164 core Reaction label validation

Layer 8 §12 now has a pure resource-loading check over the real registered
descriptor IDs supplied by its future Layer-5 catalog. It requires exact
`reaction_descriptor.<id>.label` entries in both shipped locales, non-empty
strings and per-locale uniqueness after trim, NFC and case-fold. The returned
copy is immutable. No descriptor definitions, labels or runtime Reaction
catalog were invented; resource loading is not yet wired to Layer 8.

## Five methods

- **Decision table:** complete resource succeeds; absent locale, absent key,
  empty/whitespace/non-string label and same-locale collision reject. Extra
  unrelated keys do not affect validation.
- **BVA:** zero, one and two descriptor IDs; empty, whitespace and non-empty
  labels; exact duplicate, case/space duplicate and composed/decomposed Unicode
  duplicate. Empty/duplicate/malformed IDs reject.
- **MC/DC:** for `not isinstance(label, str) or not label.strip()`, non-string
  and whitespace labels each independently reject while a nonempty string
  succeeds. The ID condition independently rejects an empty string and a
  non-string while a valid ID succeeds.
- **Property:** Hypothesis generates 1–8 unique IDs with nonempty labels and
  checks complete locale coverage and independence from later resource edits;
  seed 3145.
- **Mutation:** isolated baseline and three selected mutants in
  `tests/v3/mutation_reaction_descriptor_labels.py`: omitted Italian locale,
  accepted empty label and accepted duplicate label, all killed by pytest
  assertion failures.

## Verification

- Focused: 18 passed; full V3: 4,775 passed, seed 3145.
- Ruff lint/format: passed (722 files); mypy: passed on 266 V3 sources;
  `git diff --check`: passed.
- Live HA and actual Layer-5/8 catalog/resource integration: not run.
