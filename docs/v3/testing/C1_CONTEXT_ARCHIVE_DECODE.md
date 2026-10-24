# C1 Person and context archive decode — 2026-10-24

Contract: planning `0ca57a3`, Layer 0 §4.7 and Layer 2 §§2.5, 2.8–2.9.
The known Layer-2 archive now reconstructs typed Person,
DeclaredContextCalendarSource and GuestStayDefaults declarations. Tagged
types and exact fields are required; string collections are restored as
immutable tuples. Fresh HA Person, user and calendar inventories decide
whether the reconstructed declarations can be staged at restart. This is
one portion of a future complete RegistryCandidate rebuild.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Valid Person/context/defaults decode and restage; unknown record/root type, missing field, nonarray keyword and missing HA Person/calendar reject. |
| Boundaries | One resident, one user, one calendar source, one guest Room default; present versus absent HA references at restaging. |
| MC/DC | Valid tag/fields/array accept; wrong tag alone, missing field alone and nonarray keywords alone reject; missing Person or calendar independently rejects staging. |
| Property | Hypothesis generated 15 keyword strings; each survived canonical bytes and typed decode. |
| Mutation | Removing tag, exact field or string-array checks each failed focused tests. |

Focused context tests: 7 passed. Full V3 suite: 3,703 passed with seed
3145 and two benign pytest rewrite warnings. Ruff lint/format, mypy 181
sources and diff check passed. No live HA run or whole Layer-2 bootstrap.
