# C1 variable-route analyzer producer — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §7 and Layer 0 producer generation
fencing. A Fusion output has a fixed staged analyzer identity and a route
fingerprint computed from the current evaluated input set. The new
`VariableRouteStateProducer` binds only an immutable declared state claim
and requires its exact prepared generation to be installed before and after
building the ordinary Layer-1 `HouseFact`. The runtime supplies a lowercase
SHA-256 route digest. Fixed and variable registrations cannot overlap.

Five-method evidence:

- **Decision table:** active/inactive/same-id-copy generation, valid and
  invalid route digests, fixed/variable duplicate claim, wrong source kind.
- **Boundaries:** 63 versus 64 hex characters; lowercase valid versus
  uppercase or nonhex; empty versus one variable registration.
- **MC/DC:** registration kind and absent fixed route independently gate
  admission; installed identity and route shape independently gate fact build.
- **Property based:** generated 64-character lowercase hex routes are retained
  exactly in provenance.
- **Mutation:** three new mutants killed for inactive generation, missing
  route-length check and duplicate producer; 13 existing fixed-source
  producer mutants rerun and killed.

Focused 28 and full V3 3,446 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 152 sources and diff
check passed. The full C1 composer and active Fusion cycle still need to
create and use this port.
