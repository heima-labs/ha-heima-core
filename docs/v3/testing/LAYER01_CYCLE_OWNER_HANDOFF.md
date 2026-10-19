# Layer 0/1 cycle persistence owner: implementation handoff

Date: 2026-10-19. Authority: planning Layer 0 §§4.1, 4.4, 4.6 and Layer 1
`HouseFact`/`Provenance`. This records the next implementation boundary; it is
not a claim that an active generation or complete intake exists.

## Existing pieces and the missing owner

`StateAcceptanceCoordinator` emits accepted state transitions and a full-cycle
allocator boundary. `prepare_pending_fact` creates immutable bytes;
`FactRetryQueue` owns bounded fact payloads and loss markers;
`CycleAppendAccounting` binds append positions to `AccountingInventory` items;
`SQLiteWriterHost` serializes transactions and returns matched completions;
`CycleFactBatchWrite` atomically writes facts plus one cycle marker. None owns
the complete producer set, audit obligations, or a transaction joining the
required loss/validity/continuity writes. Startup now prepares the cycle fact
tables, but opens only a conservative process interruption.

## Required order for one cycle

1. A cycle owner pins one **validated active** generation and its closed
   producer inventory. It accepts a fresh HA intake under that lease; this
   proof is unavailable today and must not be synthesized from a test manifest.
2. On the coordinator thread, each accepted fact/audit append receives the
   next `AppendOrder`. The owner registers its accounting obligation before
   handing its immutable prepared value to the queue. No `await` separates
   allocation, registration and admission. A failed admission leaves an
   explicitly blocked obligation; it cannot be omitted from the proof.
3. An overflow retains the original obligation for every discarded append and
   records a separate loss obligation. It may resolve an append as
   `loss_declared` only in the same durable sequence as the matching loss
   metadata. A later success of an in-flight lease cannot erase newer loss or
   validity state.
4. After all evaluation phases, `complete_cycle` and
   `CycleAppendAccounting.seal` fix the **final** append boundary. The owner
   verifies all expected producers and independent audit/continuity entries,
   not only the input barrier or queue contents.
5. The serialized writer transaction composes exact fact/marker, loss,
   baseline-validity, audit and continuity writes where their contracts require
   atomicity. The SQL callback reports exact accounting membership. The owner
   acknowledges queue references and retires the watermark prefix only after
   the original completion is matched and COMMIT is known. An uncertain COMMIT
   retains the same immutable references for exact replay.
6. Process/global-gap closure is a later operation. It requires the active
   generation's complete fresh HA intake and every obligation through the
   final boundary durably written or durably declared lost. A cycle marker
   alone never satisfies it.

## Failure matrix for the first implementation blocks

| Point | Required result |
| --- | --- |
| Producer or HA source missing | No complete-intake proof; gap remains open. |
| Registration or queue admission fails | Preserve/diagnose the blocked obligation; no completeness or orderly-stop proof. |
| Overflow before/during a leased write | Track original append and new loss separately; no optimistic watermark. |
| SQL fails before COMMIT | Retain original queue and accounting refs; retry explicitly. |
| COMMIT outcome uncertain | Reopen/replay exact operation; do not acknowledge or advance watermark prematurely. |
| Cancellation during worker wait | Wait remains shielded; settle the original completion before another dispatch. |
| Complete loss-free cycle | Facts and marker may commit; process gap remains open until full intake/accounting proof exists. |
| Shutdown before producer drain | No clean marker or orderly-stop claim. |

## Next bounded code blocks

1. Bind accepted append positions to queue admission and accounting on one
   coordinator thread, with a fail-closed result for admission exceptions and
   overflow. Test exact identity, order, no omission and no `await` boundary.
2. Compose a **loss-free** cycle transaction and matched settlement through
   the existing worker, preserving one-cycle retry identity. Its success is a
   durable fact/marker result only; no watermark or historical-completeness
   claim. Test rollback, uncertain outcome and exact replay against real SQLite.
3. Add durable loss, audit and continuity obligations and their ordering before
   allowing the owner to issue an accounted-prefix proof. Test in-flight
   overflow, repeated loss and crash windows, then connect a genuine active
   intake. Only afterward wire the closure gates and HA lifecycle.

The first two blocks are deliberately narrower than a complete cycle owner.
Their APIs must keep the absent proof explicit so a caller cannot convert a
successful fact batch into `inventory_complete=True` or a closed gap.

**Status after this handoff:** `storage/loss_free_cycle_owner.py` implements
the first two blocks for already accepted state transitions only. See
`testing/LOSS_FREE_CYCLE_OWNER.md` for test evidence and limitations. The third
block, active source ownership and HA integration remain open.

**Later A1 correction:** the same owner now also writes a marker for an empty
completed cycle and accounts that marker as a continuity obligation; see
`A1_EMPTY_CYCLE_MARKER.md`. Independent audit and loss composition remain open.
