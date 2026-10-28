# C1 CA4-163/164 Reaction composed presentation

The pure presentation path uses the validated Layer-8 descriptor label and
the subject's canonical `LocationKey` for the per-locale composed collision
key. Rendering uses the current effective subject name or the staged explicit
`display_name`. Neither function changes a semantic fingerprint. The real
Layer-5 catalog still must enforce global explicit/composed uniqueness and
own presentation-only upgrade diagnostics; this slice does not claim that.

## Five methods

- **Decision table:** same descriptor/subject gives the same key; another
  locale, descriptor or Location gives a different key. A changed effective
  subject name changes rendering, not the key. An explicit name overrides
  composition. An unsupported locale rejects both paths.
- **BVA:** explicit names of 64 and 65 Unicode characters accept/reject;
  blank effective subject rejects composition; a blank subject is irrelevant
  when an explicit name is supplied.
- **MC/DC:** no compound Boolean decision exists in the changed functions.
  Locale, subject type and explicit-name branches are covered independently.
- **Property:** Hypothesis varies pairs of current subject names and proves
  the key stays fixed while each rendered suffix tracks its supplied name;
  seed 3145.
- **Mutation:** isolated green baseline and four targeted behavioral kills in
  `tests/v3/mutation_reaction_presentation.py`: dropped Location identity,
  forced English label, ignored explicit name, frozen subject name.

## Verification

- Focused: 8 passed; full V3: 4,783 passed, seed 3145.
- Ruff lint/format: passed (725 files); mypy: passed on 267 V3 sources;
  `git diff --check`: passed.
- Layer-5 catalog staging, Layer-8 rendering integration and live HA: not run.
