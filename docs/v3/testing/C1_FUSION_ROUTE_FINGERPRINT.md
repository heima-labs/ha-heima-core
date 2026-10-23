# C1 Fusion source-route fingerprint — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §6 integration details. The route
fingerprint is SHA-256 over RFC-8785 canonical JSON of the selected or
considered FactRefs and their `FactSourceFingerprint`s. Direct and
Precedence select one available source; Unanimity, WeightedQuorum and
Formula include available inputs sorted by canonical FactRef identity.
Input values, confidences, timestamps, evidence and correlation ids are
excluded. A source identity, upstream route or evaluated member change
changes the fingerprint.

Five-method evidence:

- **Decision table:** direct present/missing, precedence first/fallback/all
  missing, combining set present/partial, Formula previous-cycle member.
- **Boundaries:** zero versus one selected source; one versus two considered
  members; changing only an unused precedence fallback leaves the route fixed.
- **MC/DC:** source availability and selection independently affect route
  membership; source id and upstream route independently affect identity.
- **Property based:** generated integer readings leave the Direct route
  unchanged.
- **Mutation:** four selected mutants killed: removing source identity,
  including an unused fallback, ignoring combining availability and retaining
  declared order instead of canonical order.

Focused 6 and full V3 3,437 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 151 sources and diff
check passed. Analyzer `HouseFact` emission and active cycle integration
remain open.
