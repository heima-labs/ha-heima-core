# I4c mutation equivalences

Fresh isolated `mutmut` run on `reaction_authority.py` and
`sqlite_reaction_governance.py`, with authority, ledger and first-start tests:
654 generated; 628 killed; 26 survived. Every survivor was reviewed.

- 8 changed only opaque generated-ID prefixes. The exact prefix is not a
  contract; identity remains stable and distinct. Tests cover separate
  Reactions, guard profiles and simultaneous consent revocations.
- 12 changed only SQL keyword, identifier or column-name letter case. SQLite
  treats these spellings identically.
- 4 changed only `ValueError` text in the unreachable missing-Reaction branch
  after a valid active consent grant. The exception class and rollback are
  unchanged; the text is not an external contract.
- 1 changed a `typing.cast` type argument. `cast` has no runtime effect.
- 1 read consent from `bool(consent_granted_by)` instead of the stored boolean.
  Valid ledger rows set the actor exactly for granted consent and clear it
  exactly for revoked consent, so both project the same state. The malformed
  row case is outside the writer's reachable state space.

No unreviewed semantic survivor remains. The run used a temporary copy under
`/private/tmp`; it changed no repository source.
