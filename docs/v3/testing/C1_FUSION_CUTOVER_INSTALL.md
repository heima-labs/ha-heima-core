# C1 retained Fusion state installation — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5 and Layer 0 §4.7. A new
`FusionCycleOwner` can install the retained runtime map prepared by the
serial cutover adapter exactly once before its first cycle. It accepts only
rules in its staged DAG and state/deadlines rebased to the new composed
generation. A cycle under another generation is rejected before evaluation.
Old-generation callbacks remain inert. The caller still has to make the
durable manifest commit and cycle-boundary owner swap.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Retained pending dwell fires and forwards ancestor then descendant; old callback is ignored; unknown rule, wrong state/deadline generation, second or late install reject. |
| Boundaries | Empty retained map, one retained pending rule, first cycle, and installation after first cycle. |
| MC/DC | Correct rule and generation accept; valid rule with wrong state generation rejects; valid state with wrong deadline generation rejects; matching installed generation evaluates and mismatched cycle rejects. |
| Property | Hypothesis generated 15 dwell token/deadline pairs; every rebased pending callback completed at its due time after installation. |
| Mutation | Dropping the copied runtime map, skipping installed-generation validation, and allowing late install each failed focused tests. |

Focused Fusion cycle tests: 14 passed. Full V3 suite: 3,663 passed with seed
3145 and two benign pytest rewrite warnings. Ruff lint/format, mypy 176
sources and diff check passed. No live HA run or composed owner swap.
