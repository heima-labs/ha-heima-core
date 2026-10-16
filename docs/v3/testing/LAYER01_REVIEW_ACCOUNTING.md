# Layer 0/1 critical review and matched accounting inventory — 2026-10-16

## Review scope and result

Reviewed committed implementation HEAD `16d3b70` against current planning HEAD
`dfa779f` (clean, read-only), especially Layer 0 §§4.0–4.4/4.6/10.1 and Layer 1
fact construction. Traced `HouseFact`/state identity through state acceptance,
pending queue and eviction indexes; cycle sealing through atomic SQL; continuity
accounting/watermark through the dedicated writer and settlement. Inspected the
corresponding tests and ran the full V3 suite. This is a risk-focused review of
these paths, not a line-by-line audit of every V3 source file or live HA validation.

No new confirmed correctness defect was found in the committed paths. The earlier
full-queue repeated-admission cost is corrected. The accepted mass-eviction cost
(~307 ms locally for a 64 MiB to 32 MiB budget shrink) remains an integration
measurement item, with no HA/Pi latency claim. The principal incomplete boundary
is the documented absence of complete obligation ownership: a successful writer
completion is not proof that all accepted facts, independent audits and continuity
loss declarations through an observation barrier were persisted or declared lost.
The Layer 0 spec's 0-open CA4 status is specification evidence, not runtime proof.

## Bounded implementation slice

`storage/accounting_inventory.py` assigns one process-local sequence to each
registered fact, audit, continuity or loss obligation. It retains only pending
identifiers and one writer attempt; it stores no fact payload. A trusted SQL
callback reports exact item identities and written/loss-declared dispositions
inside its transaction. The wrapper compares that report with the dispatched
membership *before* COMMIT. The inventory removes pending identifiers only after
the original writer attempt and completion settle successfully. Failure, cancelled
waits and membership mismatch leave them pending. An exact SQL replay may return a
no-op and still resolve previously unacknowledged work.

Resolved runs project as `DurabilityRange(..., "accounted")`: every member has a
matched written or loss-declared outcome, possibly mixed. This new internal
projection preserves the semantic difference in the durable SQL records and
avoids retaining one outcome object per successful item while a preceding item
is stuck. Sparse pending items split the ranges. Prefix retirement is a trusted
future-watermark-owner call only after its own matched durable COMMIT; it cannot
retire an unresolved item or recycle a sequence. The pure continuity gate still
requires an explicitly complete producer inventory and checks the full prefix.

This slice does not authenticate an omitted producer, inspect the trusted callback's
SQL truthfulness, issue a source-ref/loss boundary receipt, or establish a complete
HA intake. Those require the concrete transaction composer and lifecycle owner.
Do not wire it to live admission or advance a production watermark from it alone.

## Test design and results

- Decision table: empty/pending, fact-only completion, independent audit/loss
  completion, loss declaration, precommit mismatch/rollback, SQL failure, closed
  refusal, explicit retry, replay no-op, duplicate/foreign settlement, incomplete
  producer inventory and retirement are exercised with real SQLite transactions.
- Boundaries: zero/one/three obligations; first/middle/last sequence; missing
  neighbor; exact/older/future retirement; one original vs duplicate/foreign
  attempt. Sparse middle acknowledgement preserves both pending neighbors.
- MC/DC: equal-length identity mismatch and disposition mismatch independently
  reject membership; a shorter report independently rejects length. Settlement
  requires both the original host and attempt; the host independently checks its
  original completion. An unresolved item independently blocks prefix retirement.
- Property testing: seed 3145, 40 generated mixed fact/audit dispositions (0–12
  entries), real SQLite; sequence and disk row oracle comes from enumerated inputs,
  while successful inventory state contains no per-item resolved copy. Shrinking
  remains enabled.
- Mutation testing: temporary two-module scope, accounting inventory plus
  continuity accounting, focused tests. Final run: **434 mutants, 315 killed,
  119 reviewed equivalents**, zero timeout/error/no-test. Most survivors alter
  noncontractual exception text. The meaningful-looking survivors were checked:
  `zip(strict=True)` changes are redundant with explicit length validation;
  the continuity `<=` change still reaches the `end < start` guard; weakening the
  inventory's host identity check still hits the host's exact-attempt fence.
  One non-equivalent sparse-range `+1` to `+2` mutation survived initially;
  the middle-receipt regression now kills it in an explicit rerun. Default retry
  and identity/outcome mutants were also killed after targeted regression tests.

Final actual-worktree V3 suite: 2,248 passed in 11.36 s. Ruff lint/format,
mypy and diff check passed; exact scope is in WORKING_CONTEXT. No live HA,
Raspberry Pi, crash/power-loss, push, merge or deployment was performed.

## Remaining gates

Compose the actual fact, independent audit and continuity/loss SQL operations with
this inventory and original queue references. Match source-ref and durable loss
metadata, then integrate the acknowledged watermark and its prefix retirement.
Prove global invalidation/closure and per-key baseline recovery separately before
live HA wiring. A trusted callback's membership report must correspond to actual
idempotent SQL writes; this generic transport cannot infer that from a result type.
