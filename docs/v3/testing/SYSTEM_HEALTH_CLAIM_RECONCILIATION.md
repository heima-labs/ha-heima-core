# Reserved `system.health` claim — spec correction

Planning `23d3e9d`, Layer 0 §4, Layer 1 §3.1, CA4-143. The composed
producer inventory omitted the now-authoritative event claim
`system.health`/`layer6.system_health`. Before the source edit, the exact
reservation test and the owner/kind collision case failed for the expected
reason: composition allowed a foreign owner to claim the event type.

| Technique | Evidence |
|---|---|
| Decision table | Exact core reservation; foreign owner; same owner with state kind; same owner with event kind. Existing parametrized claim test now covers the new row. |
| Boundary values | No claims or producers at all still includes this one reserved claim; a single overlapping external claim fails. The type is exact, not a wildcard. |
| MC/DC | The code change adds one immutable tuple member and no Boolean decision. The existing claim-conflict decisions are exercised by independent owner and kind flips. |
| Property | The existing generated and parametrized producer tests retain exclusive owner resolution across the whole composed inventory; the new exact row is checked against the authoritative tuple. |
| Mutation | Three new selected mutants in `mutation_producer_staging.py` (omit claim, wrong owner, wrong kind) killed; the full selected script killed 29/29. |

Focused suite: 82 passed. This reserves a type during candidate composition;
it does not implement the Layer-6 adapter or claim that a health fact has
been emitted. Full V3: 2,896 passed (seed 3145); mypy 83 sources, Ruff
lint/format and diff check passed.
