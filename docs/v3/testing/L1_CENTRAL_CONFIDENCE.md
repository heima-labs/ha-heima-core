# Layer-1 central confidence correction — 2026-10-23

Contract: planning `0ca57a3`, Layer 1 §4.2 and Layer 2 §5.4/§7. Review of
Fusion emission found duplicated categorical, continuous and combined
confidence arithmetic in Layer 2. The three functions now have one Layer-1
owner with input validation; Fusion and Formula call them. The new tests
would fail on the prior code because that owner did not exist.

Five-method evidence:

- **Decision table:** valid categorical/continuous/combined calls, empty
  populations, wrong combinator, bool, nonfinite and out-of-range arguments.
- **Boundaries:** categorical support zero/total/above-total; continuous
  dispersion zero/large, scale zero, floor zero/one/outside; combined singleton.
- **MC/DC:** each confidence function rejects invalid population, scale or
  member independently; min/max selects the intended logical confidence.
- **Property based:** two generated `[0,1]` confidences bound the min/max
  result and preserve the proper order.
- **Mutation:** three Layer-1 mutants killed (overcounted population, zero
  scale, averaging), plus existing Fusion/Formula selected mutants rerun.

Focused 36 and full V3 3,441 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 152 sources and diff
check passed. Active generation and analyzer fact emission remain open.
