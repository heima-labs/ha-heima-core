# C1 generic Fusion evaluation — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §§5.1, 5.4–5.5. The pure evaluator
consumes the ordered facts matching a staged `FusionRule`. Direct and
Precedence inherit one available source. Unanimity excludes unavailable
facts, enforces `min_available`, then uses the weakest agreeing confidence
for `True` or strongest dissenting confidence for `False`. WeightedQuorum
excludes unavailable weight, enforces `min_available_weight`, retains its
absolute threshold and measures support for the reported outcome against
considered weight. An available non-boolean vote is a contract violation.

Five-method evidence:

- **Decision table:** direct available/missing, precedence first/fallback,
  unanimity true/false/insufficient, quorum reached/missed/insufficient,
  non-boolean vote and mismatched input identity.
- **Boundaries:** unanimity count one versus two; quorum available weight two
  versus three; threshold exactly met; unanimous support below the fixed
  threshold yields `False` with confidence zero.
- **MC/DC:** availability and boolean type independently select exclusion or
  violation; input count and weight floors independently withhold results;
  fixed threshold determines the quorum outcome.
- **Property based:** generated nonempty boolean populations have the same
  unanimity value as `all(votes)` and preserve uniform confidence.
- **Mutation:** five selected mutants killed: treating unavailable facts as
  votes, ignoring the unanimity floor, selecting weakest dissent, rescaling
  the absolute quorum threshold and accepting a non-boolean vote.

Focused 6 and full V3 3,431 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 150 sources and diff
check passed. This pure result does not yet emit the derived `HouseFact`,
apply stability or connect to the active generation.
