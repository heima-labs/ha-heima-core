# A3 — stream-scoped retention assessment, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §§4.1/4.3/4.4 and Layer 1
canonical instants. Retention and observation continuity are independent.
An event interval must lie within its effective time retention and begin
strictly after its stream's last early-pruning instant. A state interval
also needs a retained predecessor at or before its start; early pruning at
or after that predecessor makes reconstruction uncertain.

`assess_retention_coverage` is pure. A future durable reader supplies one
`RetentionStreamEvidence` for each required binding: effective time floor,
early-pruning marker and state predecessor. Missing floor, missing state
predecessor, inconsistent position or untrusted metadata returns
`truncated`. This function neither reads records nor claims that a supplied
marker inventory is complete.

| Technique | Evidence |
|---|---|
| Decision table | Event/state; floor known/unknown/after start; early marker absent/before/at/after boundary; state predecessor absent/before/at/after start; multiple streams and metadata trust. |
| Boundary values | Event start one second before/at/after floor and marker; state predecessor at start, missing and after; early marker just before/at/after predecessor. |
| MC/DC | `floor is None` and `start < floor` independently truncate; event marker presence and ordering independently truncate; state predecessor absence and later-than-start independently truncate; metadata trust independently truncates. |
| Property | Hypothesis seed 3145 generates valid predecessor and later prune times; moving a marker from before to at/after the predecessor always changes complete to truncated. |
| Mutation | `mutation_retention_coverage.py` killed 5/5 selected mutants: ignore floor, accept event at marker, accept missing predecessor, accept pruned predecessor, trust unknown metadata. |

Focused suite: 6 passed. The durable SQL metadata and actual pruning owner
remain A3 work; this assessment cannot make a full historical read complete
without them. Full V3: 2,914 passed (seed 3145); mypy 85 sources, Ruff
lint/format and diff check passed.
