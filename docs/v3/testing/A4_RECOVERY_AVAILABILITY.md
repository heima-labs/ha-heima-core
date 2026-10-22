# A4 recovery availability rule — 2026-10-22

Planning `718d16b`, Layer 0 §7.1/§13 and CA4-151. This pure O(1) rule
consumes intake-maintained counts and transition time. It implements startup,
degraded and settling states only. The power episode rule, member intake
counter owner, entity labels, generation cutover and frozen view remain
separate A4 work; no caller treats this result as complete Recovery yet.

Decision table: startup with unread members before 60 seconds stays startup;
all first reads or 60 seconds exits; at exit the degraded threshold wins,
otherwise settling begins. Degraded stays until the condition clears, then
settling begins. Settling re-enters degraded on threshold, restarts its window
on a later availability transition, and becomes normal after 120 stable
seconds. Normal stays normal below threshold. The count threshold is
`max(2, ceil(|S|/2))`; an empty set and a one-member loss do not degrade.

Boundary values: 10 members/4–5 unavailable, 3/1–2, 1/1, empty set;
2-second fresh completion, 59/60-second timeout, 119/120-second settling,
and a transition at 119 seconds. Independent conditions for startup expiry
(unread vs elapsed), degradation (threshold vs prior state), and settling
(transition vs elapsed) are exercised with opposite outcomes. Hypothesis
generates valid counts to check that adding unavailable members cannot
remove degradation. Three selected mutants were killed: a shifted half
threshold, 119-second settling and ignored availability transition.

Focused tests: 11 passed. Full V3 suite: 3,140 passed with
`PYTHONHASHSEED=3145`. Mypy passed 114 source files; Ruff lint/format and
`git diff --check` passed. These are local tests, not live HA evidence.
