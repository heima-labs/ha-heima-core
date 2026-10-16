# Prompt for Claude — CA4-109 runtime health: recovery and transition identity

> **RESOLVED by CA4-110, planning `907fdf2` (2026-10-16).** Both blockers below
> are historical. Identity is now [run_id, transition_sequence], no episode_sequence.
> Persistence cause follows retained failed kinds OR no commit since latest failure.
> See current L0 §10.1/§13 and testing/RUNTIME_HEALTH.md for implementation evidence.
> The obsolete formula and stop instruction below are retained only as review history.

## Context / scope

Planning: `../ha-heima-component-v3-planning`, `feat/v3-planning`, clean HEAD
`e170995`. Implementation: `feat/v3-implementation`, source HEAD `7c77c49`.
Planning is read-only for Codex. Read Layer 0 §10.1, §13 first health criterion,
§4.1/§4.4/§4.5/§4.7; Layer 6 §4.3 and §11; Layer 8 §10.3;
reviews/CA4-109.md and its backlog entry. This note is not normative.

The supplied implementation prompt requires review before new code, and stopping
for an undecided rule. Review found the following two blockers. No runtime health
contract/tracker/consumer wiring has been implemented and no planning file edited.
Do not change clock gaps, overflow/re-seed or resource telemetry to resolve these.

## Existing-code review

1. No single persistence-health owner exists. SQLiteTransactionWriter.run reports
   one operation's result only after COMMIT, and closes a failed/uncertain writer.
   Construction and connection setup can fail separately. Runtime queues know
   retained work and explicit retry/ack bookkeeping, not why an operation failed.
   continuity_accounting checks provided durable-prefix proofs, not storage health.
   A queue retry/loss/pending item is not evidence of a failed durable write.
2. Proposed implementation owner (not implemented):
   `runtime/persistence_health.py`, the serialized coordinator's persistence-health
   state, fed by the dedicated persistence host's actual operation outcomes across
   durable paths. It would feed the runtime health tracker, never derive a cause
   from queue size, overflow, open gaps or incomplete coverage. The SQL primitive
   stays worker-owned and does not call Layer 6/8 or own runtime error episodes.
   The shared persistence dispatch/settlement host is itself still pending.
3. ComposedGenerationManifest is a validated record, not activation proof.
   state_producers uses an injected active-producer-generation reader and identity
   fencing; it does not implement committed composed activation/bootstrap or know
   whether the whole runtime has an active manifest. Therefore no_active_manifest
   must remain an explicit tested input until activation exists. Missing a producer
   binding must not be substituted for missing an active manifest.
4. Existing retry budget/pending docstrings refer to RuntimeHealthSnapshot §9,
   resource telemetry (enforceable memory limit), not §10.1 runtime error. No current
   health/error implementation or naming conflation found; no renaming necessary.
5. Queue overflow/loss and clock diagnostics remain degradation. A failed write
   and overflow may coexist; each has independent evidence. Neither durable-prefix
   incompleteness nor a still-open global gap establishes storage failure/recovery.

## Blocker 1 — exact end of persistence_write_failing

Layer 0 §10.1 says “durable writes are failing”; §13 says “recovery of both”;
Layer 6 §11 says restored uses the durable path once storage works again. None
specifies which observed success clears this cause. The existing writer accepts
arbitrary trusted operations: even `run(lambda connection: 42)` can return after
an empty COMMIT. A successful return alone need not mean an actual durable write.

Concrete sequence, active manifest remains present throughout:

1. A real accepted-fact transaction fails (e.g. disk full); cause becomes true.
2. The host recreates the discarded connection successfully, but writes nothing.
3. A read-only/no-op transaction commits successfully.
4. A real small metadata/outbox write commits, while the prior fact work remains
   queued; a subsequent fact write may still fail.

Please define at each step whether the cause stays true or clears. Is the recovery
criterion the first successful **actual durable write** on the common writer,
retry success for the failed class/work, or a different explicit proof? Is a backlog
allowed to remain while the cause clears? Connection setup/read/no-op success must
not be silently selected as that proof by implementation. Also specify the reporting
scope for failed open/setup attempts versus actual failed writes, so a discarded
writer's closed-state precondition is not repeatedly reported as a new disk failure.

No criterion is chosen here. Reuse existing write outcomes; do not add an invented
health probe, periodic grace interval, re-seed completion or queue-drain requirement.
Add a normative acceptance case with a failed real write and subsequent successes
of these different kinds, including a fresh actual failure after recovery.

## Blocker 2 — distinct cause changes share operation_id

Layer 0 §10.1 defines:

    sha256("system.health.operation.v1:" + RFC8785(
        [run_id, episode_sequence, phase, causes]))

Within the SAME run and still-open episode 1:

| Transition | Current causes | phase |
|---|---|---|
| 1 | persistence_write_failing | error_opened |
| 2 | no_active_manifest, persistence_write_failing | causes_changed |
| 3 | persistence_write_failing | causes_changed |
| 4 | no_active_manifest, persistence_write_failing | causes_changed |

Transitions 2 and 4 have identical hash inputs despite being distinct changes.
Their detected_at values differ. If the persistence cause instead clears/reappears
while no_active_manifest remains, the same collision is possible with healthy
storage for the returning pair.

Executed the normative formula with the existing canonical encoder and hashlib,
run_id `ca4109-reproducer-run`: transitions 2 and 4 both produce
`62ed0003184a8f4ade6a9eea5f43fe9473c401d6576d978b298ee9af7c6f1694`.
This is identical input, not a cryptographic collision. No new tracker was used.

Layer 0 §4.5 and Layer 6 §4.3 uniquely identify an operation/audit record by
(notification_kind, operation_id): an exact retry returns the existing record,
a different payload under that key rejects. Layer 6 §7.6 also derives its
notification_key from operation_id. Thus a later real cause change can be treated
as an old operation or rejected for its different timestamp, contradicting the
one-occurrence-per-transition contract in §10.1.

Please distinguish occurrence identity from retry identity explicitly. A stable
per-transition sequence/identity could distinguish transitions 2 and 4 while
reusing the same identity for retries of transition 2; this is only a candidate,
not an implemented decision. Update the normative derivation and dependent
references. Do not treat a return to previously seen causes as repeated identical
input: there was an intervening real change. Add the four-transition acceptance
case and assert different IDs for 2/4 and stable full occurrence on exact retry.

## Resume / deliverable

Clarify both in Layer 0 and reconcile Layer 6/8/registry/review/backlog as needed.
Return exact sections and commit. Codex can then implement the pure immutable
contract, canonical causes and ID derivation, cause tracker, consumer interface
and agreed persistence-owner wiring, with five-method tests. Activation remains
an explicit input; no Layer 6/8 implementation in the slice.

Only the hash reproducer ran during this review. No new runtime tests, Ruff/mypy,
full suite or mutation campaign were run: production code is unchanged. Prior
verified implementation baseline remains 1988 tests at 7c77c49. This clarification
and handoff are documentation only, uncommitted; no completed code block exists
in this stopped review, and the supplied prompt says not to commit unless asked.
