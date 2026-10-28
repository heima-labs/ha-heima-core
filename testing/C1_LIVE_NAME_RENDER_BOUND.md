# C1 live HA name rendering bound

Layer 2 §2.7 and Layer 6 §8.1 require live HA names over 64 Unicode
characters to be truncated at rendering. The Opening and Reaction composed
renderers previously forwarded the whole live name. Regression tests at 65
characters failed on the prior code for that exact reason (2 failed, 4
passed). A shared pure helper now trims, NFC-normalizes and bounds the
effective subject name before either composed renderer uses it. Stable
collision keys and semantic fingerprints are unchanged.

## Five methods

- **Decision table:** explicit names bypass live-name lookup; live names are
  normalized and truncated in both Opening and Reaction compositions; empty
  live names reject.
- **BVA:** 63, 64 and 65 Unicode characters for both renderers, plus a
  decomposed character spanning the 64-character boundary.
- **MC/DC:** no new compound Boolean decision was introduced. Existing
  explicit/composed branches are exercised separately; the helper's exact
  boundary is exercised on each side.
- **Property:** existing Reaction Hypothesis tests vary current subject
  names and prove the stable collision key stays fixed while rendering tracks
  the current name; seed 3145. The new boundary cases pin the finite limit.
- **Mutation:** isolated green baseline; omitted truncation and truncation
  before NFC were killed by targeted test failures in
  `tests/v3/mutation_live_name_bound.py`. The four existing Reaction
  presentation mutants were also rerun and killed.

## Verification

- Focused Opening/Reaction: 23 passed; full V3: 4,791 passed, seed 3145.
- Ruff lint/format: passed (726 files); mypy: passed on 267 V3 sources;
  `git diff --check`: passed.
- Live HA: not run.
