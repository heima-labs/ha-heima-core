# C1 non-Formula Fusion value contracts — 2026-10-25

Contract: planning `1aba40d`, Layer 2 §2.3/§9. A pure resolver consumes
ordered, already staged `FactValueContract`s. Direct inherits its exact one
input; Precedence requires every input contract to equal the first and
inherits it; Unanimity and Weighted Quorum require boolean inputs and declare
boolean output. Formula output remains owned by its core validator.

This function is not yet connected to the Fusion DAG staging pass. Core
structured claim contracts and Formula self-memory output ordering require
the requested specification clarifications before an all-claims pass can be
completed.

## Five-method evidence

| Method | Evidence |
| --- | --- |
| Decision table | Direct, Precedence and both boolean votes accept their valid contracts; Precedence rejects mixed kind, vocabulary or unit; votes reject categorical input; Formula routes to core validator. |
| Boundaries | Zero versus one Direct input; one through eight identical Precedence inputs; two equal versus two differing contracts. |
| MC/DC | Direct arity, Precedence equality and vote boolean-kind conditions independently change acceptance. |
| Property | Hypothesis varies all five representative contracts and one to eight identical inputs; Precedence always returns the identical contract. |
| Mutation | Disabling Direct arity, Precedence equality or vote-kind checks each failed focused tests. |

Focused tests: 13 passed. Full V3 suite: 3,804 passed with seed 3145 and two
benign pytest rewrite warnings. Ruff lint/focused format, mypy 189 sources
and diff check passed. Repository-wide formatter still reports the same two
pre-existing Fusion files. No live HA run, push or merge.
