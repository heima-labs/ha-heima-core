# I7 offline fact audit — mini-spec for developer approval

Status: proposed implementation design; this document does not authorize code or a home installation. Scope is the I7 audit of a copied V3 database, not downloadable diagnostics or another phase. The planning worktree remains read-only.

## Input and read boundary

- Required CLI inputs: `--db` pointing to a coherent copy of `heima_v3.sqlite3`, `--from` and `--to` as UTC `EvidenceInstant`s. Construct `HistoryInterval(from, to, include_start=True, include_end=False)` using the existing contract; reject an invalid interval. Decode `HouseFact.when` before applying the interval because `when` is inside `fact_bytes`, not a SQL column. Evaluate row integrity across the copy; use the interval for reported fact counts, timeline findings and the selection of reported decision chains. Resolve the phases and decision facts of a selected chain across the whole copy, so a `decision` phase before `from` is not reported as missing.
- Accept a copy made with the SQLite backup API or `VACUUM INTO`, or a copy of the database and its `-wal` and `-shm` files taken while HA is stopped. The database uses WAL (`storage/sqlite_transactions.py`). Open only the copy with SQLite `mode=ro` (or `immutable=1` for a complete, quiescent snapshot); set query-only behavior and use one read transaction for a consistent view. Never open the live database, write a schema, checkpoint, or alter HA.
- Reject a missing/incoherent copy or required schema with a nonzero exit and a bounded error report. Never try to repair it. Do not copy or install anything on the home system as part of the script.

## Output

Emit one JSON object on stdout; diagnostics about invocation failures go to stderr. Include `schema_version`, input interval and endpoint flags, database integrity status, count groups, continuity evidence, provenance counts, chain results, rejected rows and anomalies. Use stable identifiers (`run_id`, `cycle_id`, `ordinal`, `fact_type`, `apply_step_id`, `event_id`) for findings and deterministic ordering. Do not emit full fact values, evidence, raw `fact_bytes`, HA identifiers or user identities. Report a bounded error class and stable row key for each rejected row. A nonzero exit signals an invalid input or audit anomaly; uncertain historical completeness is an explicit report state, not a fabricated pass.

## Fact decoding and counts

- Read `cycle_commit_markers_v1` and `cycle_facts_v1`. Decode every selected fact with existing `decode_queued_fact(encoded, value_decoder=identity, test_mode=False)`, where `identity(fact_type, value)` returns `value` unchanged. The codec validates the envelope, source and canonical re-encoding; the identity decoder follows `tests/v3/storage/test_queued_fact_codec.py`. Perform additional typed value checks only for `reaction.decision.*` (`ReactionDecisionValue`, Layer 5 §5.2; an `available=False` decision fact emitted at generation invalidation or Reaction removal is valid and carries no decision value) and `actuator.target_lifecycle` (phase-exact fields, Layer 5 §6.1). State clearly in the report that all other types have envelope-level validation only. Reject a row that fails decoding and exclude it from accepted-fact and provenance counts.
- Count retained accepted rows by `fact_type`, `kind` (`state`/`event`), run, and `FactSource.kind`/`source_id`; separately count markers, empty marked cycles, rejected rows and findings. State is write-on-change; events append occurrences except the named append-once families. Counts describe retained rows, never all HA reads, evaluations or events before retention.
- Check `reaction.decision.*` and `actuator.target_lifecycle` against their core-reserved `FactTypeClaim`s and row kinds. Other fact types may have staged producer claims that a copy alone cannot prove; report their claim status as unverified rather than inventing an owner or flagging every staged type. Do not audit `actuator.apply_outcome`: it has no spec owner or runtime consumer for this slice. Do not change its existing code.

## Row and append-once invariants

Treat these as anomalies: a fact without its `(run_id, cycle_id)` marker; decoded envelope `order` differing from row `(cycle_id, ordinal)`; non-increasing ordinals or regressing `when` within a cycle; a `cycle_facts_v1` target-lifecycle row without a `cycle_event_operations_v1` row for the same `(run_id, cycle_id)` whose `fact_bytes` equal the canonical bytes of the decoded `fact` member (the operation table stores `house_fact_canonical_bytes(fact)`, while `cycle_facts_v1.fact_bytes` stores the `{fact, order}` envelope, so raw row bytes never match); an invalid target `event_id` (SHA-256 of RFC-8785 canonical JSON `[apply_step_id, phase]`); duplicate phase for one `apply_step_id`; any phase without its `decision`; or `complete_observation` after `closed`. Check append-once operation identity without treating `operation_id` as a new fact identity. A marked cycle with zero facts is valid.

Order all rows globally by `(cycle_id, ordinal)`. `cycle_id` is monotonic across runs: a new run continues from the maximum durable marker or global-loss invalidation cycle (`storage/read_durable_clock_floor.py`), so `run_id` (random per process) never orders rows and a process interruption never creates a `cycle_id` gap. Use this global order for target-phase chronology across runs.

Classify an ordinal gap inside a cycle as explained only when (a) an append-once event of that cycle's batch is already recorded in an earlier cycle's `cycle_event_operations_v1` row, or (b) the cycle's instant (`completed_at` and the `when` of its neighbouring facts) lies within a recorded `stream_queue_losses_v1` interval. Loss records hold only `stream_ref`, `first_lost_at` and `last_lost_at`, so an explanation identifies the overlapping loss interval, never the lost fact. Classify a gap in the global `cycle_id` sequence as explained only by an overlapping `global_queue_loss_epochs_v1` epoch. Otherwise report the gap with reason `unexplained`. Do not assume a gap is loss solely from a number.

The marker stores only `(cycle_id, completed_at)`, not the allocated append count. Lost trailing ordinals of a cycle are therefore undetectable offline. State this limit in the report; do not claim to verify that a loss-free cycle contains every allocated append (Layer 0 §4.2; `compose_loss_free_cycle` enforces it only at write time). No production path runs `MaintainHistory` during I7: any `stream_early_pruning_v1` or `fact_type_time_pruning_v1` row, or a pruned predecessor, is an anomaly in this phase.

## Continuity and retention

Inspect the durable continuity watermark, process interruption and closure records, clock gaps, ordinary and global queue-loss records, source-age gap records, stream bindings, and time/early-pruning markers for the interval. Report recorded boundaries and affected stream identities, separating `retention_coverage` from observation gaps. Use Layer 0 §4.4 reason names: `process_interruption`, `clock_discontinuity`, `queue_overflow`, `required_stream_unavailable`, `continuity_metadata_unknown`. Unknown or missing required metadata is incomplete/uncertain, never complete; a window crossing a gap is not zero-event evidence.

This offline report is limited to durable evidence in the copy. `ReadHistoricalResult` also expects live acknowledgement state and staged binding proofs unavailable here, so the script must not certify full historical completeness from a quiet-looking database. Report observed gaps, retention limits and explicit uncertainty independently.

## Provenance and decision-to-apply chain

- `decode_queued_fact(..., test_mode=False)` applies `validate_runtime_source_shape`. A row with `FactSource.kind` or `actor_type` equal to `test` or `legacy` is rejected and reported with stable key and error class, never counted as a valid `FactSource`. For accepted rows, aggregate the closed `FactSource` vocabulary, source IDs, configuration fingerprints and correlation IDs without printing person identity. A `correlation_id` is causal context, not authorization proof (Layer 0 §5).
- Build chains only from `reaction.decision.*` state facts and `actuator.target_lifecycle` event facts. Match a decision fact to a target `decision` phase on equal `reaction_id`, `configuration_generation_id`, `reaction_activation_id` and cycle `correlation_id`; match target phases to each other only on `apply_step_id`. Check the target phase identity and chronology rules above. If a matching decision row was not persisted, output `link_not_provable`, not an error: the decision state is written only when it changes. Do not use `actuator.apply_outcome` to complete the chain.
- A `decision_kind=already_satisfied` sends no call; `service_completed` records execution audit only. Neither is physical confirmation. Only a valid coherent `complete_observation` phase is reported as such, and absence of that phase cannot be replaced with service-call success.

## Planned implementation and acceptance

Planned script: `scripts/v3_audit_offline.py`, run with `.venv-v3`: importing the codec loads `custom_components/heima/__init__.py`, which imports the HA adapters. The `ruff` and `mypy` gates in `scripts/v3_gates.sh` cover only `custom_components/heima/v3` and `tests/v3`; the implementation slice adds the script path to those gates. Planned tests: temporary SQLite copies with a marked empty cycle; committed state and event rows; a rejected `test`/`legacy` source; missing marker and order mismatch; explained and unexplained ordinal/cycle gaps; target phases with valid and invalid operation rows/hash/order; a matching decision and an unchanged decision without a persisted row; known and unknown continuity metadata; interval endpoint cases. Tests use synthetic V3 fixtures only, never a home database.

Acceptance requires deterministic JSON with no full payloads, no writes to the copy, correct rejected-row accounting, all listed invariants and gap classifications, separate retention/continuity reporting, and `link_not_provable` for a valid write-on-change case. Documentation-only preparation runs `git diff --check`; script implementation and its gates wait for developer approval.

## Contract owners

Planning `docs/specs/v3/contract_registry.json`: Layer 0 §§4.1–4.4 (storage, write policy, retention, continuity), §4 fact claims, §5 (`FactSource`); Layer 1 §§3.1, 4 (`HouseFact` events and provenance); Layer 5 §5.2 (decision state), §6.0.1 (service versus physical result), §6.1 (target lifecycle). The implementation schema and codec are `storage/sqlite_cycle_batch.py`, `storage/queued_fact_codec.py` and the named continuity storage modules. The I7 scope and pre-code approval requirement are in `docs/v3/DEVELOPMENT_PLAN.md` §I7.

## Open questions

None for this documentation revision. The decoder, unprovable decision links and offline continuity limit follow the developer-approved corrections above.
