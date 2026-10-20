# A2 contract audit — 2026-10-20

Reviewed implementation HEAD `1e5fba5` on `feat/v3-implementation`; the worktree was clean. The planning worktree was clean at `4b70938`. Its Layer 0 §§4.2, 4.4, 4.6 and the registry `L0-RETRY-QUEUE` dependency closure remain the governing contract. The intervening planning commits changed audit records, not these normative sections.

| Layer 0 requirement | Reviewed A2 mechanism | Finding |
|---|---|---|
| End-of-cycle fact and `CycleCommitMarker` atomicity (§4.2) | `CycleFactBatchWrite`, `QueueAttemptBatchWrite`, all three cycle owners, real SQLite failpoints | No mismatch found. A failed transaction gives no partial successful cycle. |
| Exact original receipt and retry (§4.2, §4.4) | `SQLiteWriterHost`, `AccountingInventory`, exact/absent probes, original queue leases, in-flight prefix settlement | No mismatch found. Uncertain receipts retain ownership until matched proof and settlement. |
| Canonical byte budget, ordinary then exceptional eviction (§4.6) | `retry_queue_budget`, `FactRetryQueue`, `overflow_admission`, charged prepared boundaries and loss metadata | No mismatch found in the policy and queue mechanisms. Health-snapshot publication into the live owner belongs to later runtime wiring. |
| Loss interval and original obligation settlement (§4.4, §4.6) | Stream/global loss values, SQL compositor, overflow and in-flight owners, baseline invalidation | No mismatch found. Individual boundary loss requires global coverage from cycle intake through completion; it never becomes a written cycle marker. |
| Earlier write must not erase later loss (§4.6) | Queue marker identity on acknowledgement, exact-prefix settlement preserving pending loss metadata | No mismatch found. The late global-loss regression and its mutation distinguish this case. |
| Bounded retry state (§4.6) | Single shared queue budget, compacted discarded obligations, exact-prefix settlement that releases proved predecessor batches | No growing owner proof chain remains on repeated uncertain exact receipts. Direct compositor callers can still explicitly build a chain; no production owner currently does so. |

The audit does **not** claim an integrated Home Assistant cycle runner, health-snapshot wiring, historical reader, or orderly shutdown; those are A3/A4 work. The previously approved synchronous mass-eviction latency limitation remains as recorded in `WORKING_CONTEXT.md`; no new latency threshold or device measurement is inferred.

Planning finding `F-L0-06` remains pending: Layer 0 §4.4/§4.6 permits a discarded hold-audit fact to be resolved by a durable overflow declaration, while restatements in §6.4/§13 say the watermark waits for that fact's acknowledgement. A2 records the fact and loss obligations separately and does not decide the later watermark rule. Resolve that wording before A3 makes the watermark decision definitive.

**Resolution, 2026-10-20:** Planning commit `e92234c` corrected the §6.4/§13 restatements, overview and recap. A valid discarded hold-audit item resolves for watermark accounting only after its `queue_overflow` boundary is durably acknowledged; the affected audit interval stays incomplete. An audit fact rejected before queue admission remains a continuity blocker. The [F-L0-06 scenario review](../../../../ha-heima-component-v3-planning/docs/specs/v3/reviews/resolutions/F-L0-06.md) records the cases. No A2 source change was required; this documentation update did not rerun runtime tests.

Evidence for the final two code blocks: 2,854 V3 tests passed with seed 3145, mypy 80 source files, Ruff, diff check and 33 selected owner mutants. Earlier A2 evidence files cover the queue, SQL compositor, baseline, overflow owner, loss-free owner and writer-host failure matrices. No live HA or hardware benchmark was run in this audit.
