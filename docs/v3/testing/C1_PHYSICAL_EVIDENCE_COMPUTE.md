# C1 physical-evidence Formula computation — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.3. Given a typed resolved plan,
`compute_physical_evidence` drops unavailable inputs, rejects available
non-booleans, removes conflicted correlation groups, and retains one
directional vote per remaining group by greatest weighted confidence.
Primary/immediate true evidence short-circuits the true threshold. False
requires every configured required group to hold a non-conflicted false
vote. It returns categorical support for the winning direction and a total
of unscaled weights for all retained directional votes. The common Formula
result boundary turns an available non-boolean exception into an unavailable
result with a contract-violation diagnostic.

Five-method evidence:

- **Decision table:** immediate true, correlated true siblings, conflicting
  group, missing required false group, sufficient false votes, mixed true and
  false votes in independent groups, and available non-boolean input.
- **Boundaries:** immediate true at confidence zero yields support zero but
  positive total; a false vote exactly meets its threshold.
- **MC/DC:** immediate shortcut and score threshold independently select
  true; required-group coverage and false score independently select false;
  group conflict independently removes its vote.
- **Property based:** the prior generated configuration property exercises
  positive directional weights at an exact threshold.
- **Mutation:** selected mutants killed for counting a conflicted group,
  omitting immediate-primary confirmation and ignoring required false groups.

The resolved plan is core-internal. Its Sensor profile binding and formula
registration remain open pending the staged-context signature decision;
numeric Formula unit claims are unaffected by this computation.

Focused 19 and full V3 3,521 passed with seed 3145 and the session-local
Hypothesis no-deadline profile (two pytest rewrite warnings). Ruff
lint/format, mypy 161 sources and diff check passed.
