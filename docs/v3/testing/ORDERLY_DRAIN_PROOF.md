# Compact all-written orderly drain proof

Owning contract: planning Layer 0 §4.4 at `9b93c16`. An orderly observation
stop requires every accepted fact and audit item through its final observation
barrier to be durably written. The ordinary continuity watermark accepts
`loss_declared` as accounted; that weaker condition cannot prove an orderly
drain.

`AccountingInventory.freeze_orderly_drain` captures the final process-local
barrier and rejects later registrations. Existing obligations may still be
dispatched and settled. The inventory retains the first matched
`loss_declared` sequence as one integer, even after range retirement.
`require_written_drain` issues a factory-only immutable proof only when no
obligation or writer attempt is pending, no matched loss occurred, the caller
affirms complete producer inventory, and no producer blocker is present. A
failed transaction never records a loss; its original item may be retried and
settled as written.

The proof is process-local and does not write an observation-stop marker. The
future lifecycle owner must freeze every producer's admission before selecting
the final barrier, prove its inventory is complete and supply truthful SQL
receipts. This module cannot discover omitted producers or authenticate an
arbitrary SQL callback.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | Unfrozen/frozen; pending/settled; written/loss declared; complete/incomplete inventory; blocked/unblocked producer; failed COMMIT/retry. |
| Boundary value analysis | Empty sequence zero may prove an empty drain; first accepted item blocks until settlement; one retired declared loss still blocks; duplicate freeze and registration after freeze reject. |
| MC/DC | Pending, declared loss, incomplete inventory, and producer blocker each independently prevent proof while other guards are satisfied; freeze independently prevents admission. |
| Property-based testing | Forty generated lists of fact/audit `written` and `loss_declared` outcomes are settled and retired; proof exists exactly when all outcomes are `written`. Seed 3145. |
| Mutation testing | Five targeted mutants remove freeze admission, loss memory, pending check, completeness check, or producer blocker; all were killed. |

The initial regression was red at import because `OrderlyDrainProof` did not
exist. Full V3 suite: 2,394 passed, seed 3145. Ruff, format, mypy on 61
sources, and diff check passed. No live HA test ran.
