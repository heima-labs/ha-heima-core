# C1 Person classification candidate — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §2.8. `stage_persons` accepts only a
tuple of concrete `Person` classifications and immutable HA person/user id
snapshots. It rejects empty, duplicate or absent HA person ids, duplicate
non-null user links and absent HA users. Its maps are immutable and omit
unclassified HA persons. The stored role and user link remain the staged
semantic values; live HA names and administrator flags are outside this
candidate. Person-derived evidence and household presence from §2.8.1 are
subsequent work.

Five-method evidence:

- **Decision table:** resident with user link, unclassified HA person,
  duplicate person, duplicate linked user, missing person and missing user.
- **Boundaries:** empty person/user ids and invalid role are rejected; a
  `None` user link is valid and can repeat across persons.
- **MC/DC:** person presence and uniqueness independently gate a candidate;
  a non-null user must independently be present and unique.
- **Property based:** generated distinct HA ids stage exactly the declared
  Person subset and no user links.
- **Mutation:** selected mutants killed for admitting a missing person,
  duplicate person or duplicate linked user.

Focused 8 and full V3 3,529 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 162 sources and diff check passed.
