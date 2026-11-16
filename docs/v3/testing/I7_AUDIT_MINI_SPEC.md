# I7 offline fact audit — mini-spec for developer approval

Status: proposed implementation design; this document does not authorize code or a home installation. Scope is the I7 audit of a copied V3 database, not downloadable diagnostics or another phase. The planning worktree remains read-only.

## Input and read boundary

- Required CLI inputs: `--db` pointing to a coherent copy of `heima_v3.sqlite3`, `--from` and `--to` as UTC `EvidenceInstant`s. Construct `HistoryInterval(from, to, include_start=True, include_end=False)` using the existing contract; reject an invalid interval. Decode `HouseFact.when` before applying the interval because `when` is inside `fact_bytes`, not a SQL column. Evaluate row integrity across the copy; use the interval for reported fact counts, timeline findings and decision chains.
- Accept a copy made with the SQLite backup API or `VACUUM INTO`, or a copy of the database and its `-wal` and `-shm` files taken while HA is stopped. The database uses WAL (`storage/sqlite_transactions.py`). Open only the copy with SQLite `mode=ro` (or `immutable=1` for a complete, quiescent snapshot); set query-only behavior and use one read transaction for a consistent view. Never open the live database, write a schema, checkpoint, or alter HA.
- Reject a missing/incoherent copy or required schema with a nonzero exit and a bounded error report. Never try to repair it. Do not copy or install anything on the home system as part of the script.

## Output

Emit one JSON object on stdout; diagnostics about invocation failures go to stderr. Include `schema_version`, input interval and endpoint flags, database integrity status, count groups, continuity evidence, provenance counts, chain results, rejected rows and anomalies. Use stable identifiers (`run_id`, `cycle_id`, `ordinal`, `fact_type`, `apply_step_id`, `event_id`) for findings and deterministic ordering. Do not emit full fact values, evidence, raw `fact_bytes`, HA identifiers or user identities. Report a bounded error class and stable row key for each rejected row. A nonzero exit signals an invalid input or audit anomaly; uncertain historical completeness is an explicit report state, not a fabricated pass.

## Fact decoding and counts

- Read `cycle_commit_markers_v1` and `cycle_facts_v1`. Decode every selected fact with existing `decode_queued_fact(encoded, value_decoder=identity, test_mode=False)`, where `identity(fact_type, value)` returns `value` unchanged. The codec validates the envelope, source and canonical re-encoding; the identity decoder follows `tests/v3/storage/test_queued_fact_codec.py`. Perform additional typed value checks only for `reaction.decision.*` (`ReactionDecisionValue`, Layer 5 §5.2) and `actuator.target_lifecycle` (phase-exact fields, Layer 5 §6.1). State clearly in the report that all other types have envelope-level validation only. Reject a row that fails decoding and exclude it from accepted-fact and provenance counts.
- Count retained accepted rows by `fact_type`, `kind` (`state`/`event`), run, and `FactSource.kind`/`source_id`; separately count markers, empty marked cycles, rejected rows and findings. State is write-on-change; events append occurrences except the named append-once families. Counts describe retained rows, never all HA reads, evaluations or events before retention.
- Check `reaction.decision.*` and `actuator.target_lifecycle` against their core-reserved `FactTypeClaim`s and row kinds. Other fact types may have staged producer claims that a copy alone cannot prove; report their claim status as unverified rather than inventing an owner or flagging every staged type. Do not audit `actuator.apply_outcome`: it has no spec owner or runtime consumer for this slice. Do not change its existing code.

## Row and append-once invariants

Treat these as anomalies: a fact without its `(run_id, cycle_id)` marker; decoded envelope `order` differing from row `(cycle_id, ordinal)`; non-increasing ordinals or regressing `when` within a cycle; a `cycle_facts_v1` target-lifecycle row without an identical-byte `cycle_event_operations_v1` row for the same `(run_id, cycle_id)`; an invalid target `event_id` (SHA-256 of RFC-8785 canonical JSON `[apply_step_id, phase]`); duplicate phase for one `apply_step_id`; any phase without its `decision`; or `complete_observation` after `closed`. Check append-once operation identity without treating `operation_id` as a new fact identity. A marked cycle with zero facts is valid.

Classify an ordinal gap as explained only when the stored evidence supports an append-once event already recorded in an earlier cycle or a `stream_queue_losses_v1` loss; classify a `cycle_id` gap within a run as explained only by a relevant `global_queue_loss_epochs_v1` epoch or process interruption. Otherwise report the gap and reason `unexplained`. Do not assume a gap is loss solely from a number. A demonstrably loss-free cycle must contain every allocated append (Layer 0 §4.2; `compose_loss_free_cycle`). No production path runs `MaintainHistory` during I7: any `stream_early_pruning_v1` row or pruned predecessor is an anomaly in this phase.

## Continuity and retention

Inspect the durable continuity watermark, process interruption and closure records, clock gaps, ordinary and global queue-loss records, source-age gap records, stream bindings, and time/early-pruning markers for the interval. Report recorded boundaries and affected stream identities, separating `retention_coverage` from observation gaps. Use Layer 0 §4.4 reason names: `process_interruption`, `clock_discontinuity`, `queue_overflow`, `required_stream_unavailable`, `continuity_metadata_unknown`. Unknown or missing required metadata is incomplete/uncertain, never complete; a window crossing a gap is not zero-event evidence.

This offline report is limited to durable evidence in the copy. `ReadHistoricalResult` also expects live acknowledgement state and staged binding proofs unavailable here, so the script must not certify full historical completeness from a quiet-looking database. Report observed gaps, retention limits and explicit uncertainty independently.

## Provenance and decision-to-apply chain

- `decode_queued_fact(..., test_mode=False)` applies `validate_runtime_source_shape`. A row with `FactSource.kind` or `actor_type` equal to `test` or `legacy` is rejected and reported with stable key and error class, never counted as a valid `FactSource`. For accepted rows, aggregate the closed `FactSource` vocabulary, source IDs, configuration fingerprints and correlation IDs without printing person identity. A `correlation_id` is causal context, not authorization proof (Layer 0 §5).
- Build chains only from `reaction.decision.*` state facts and `actuator.target_lifecycle` event facts. Match a decision fact to a target `decision` phase on equal `reaction_id`, `configuration_generation_id`, `reaction_activation_id` and cycle `correlation_id`; match target phases to each other only on `apply_step_id`. Check the target phase identity and chronology rules above. If a matching decision row was not persisted, output `link_not_provable`, not an error: the decision state is written only when it changes. Do not use `actuator.apply_outcome` to complete the chain.
- A `decision_kind=already_satisfied` sends no call; `service_completed` records execution audit only. Neither is physical confirmation. Only a valid coherent `complete_observation` phase is reported as such, and absence of that phase cannot be replaced with service-call success.

## Planned implementation and acceptance

Planned script: `scripts/v3_audit_offline.py`. Planned tests: temporary SQLite copies with a marked empty cycle; committed state and event rows; a rejected `test`/`legacy` source; missing marker and order mismatch; explained and unexplained ordinal/cycle gaps; target phases with valid and invalid operation rows/hash/order; a matching decision and an unchanged decision without a persisted row; known and unknown continuity metadata; interval endpoint cases. Tests use synthetic V3 fixtures only, never a home database.

Acceptance requires deterministic JSON with no full payloads, no writes to the copy, correct rejected-row accounting, all listed invariants and gap classifications, separate retention/continuity reporting, and `link_not_provable` for a valid write-on-change case. Documentation-only preparation runs `git diff --check`; script implementation and its gates wait for developer approval.

## Contract owners

Planning `docs/specs/v3/contract_registry.json`: Layer 0 §§4.1–4.4 (storage, write policy, retention, continuity), §4 fact claims, §5 (`FactSource`); Layer 1 §§3.1, 4 (`HouseFact` events and provenance); Layer 5 §5.2 (decision state), §6.0.1 (service versus physical result), §6.1 (target lifecycle). The implementation schema and codec are `storage/sqlite_cycle_batch.py`, `storage/queued_fact_codec.py` and the named continuity storage modules. The I7 scope and pre-code approval requirement are in `docs/v3/DEVELOPMENT_PLAN.md` §I7.

## Open questions

None for this documentation revision. The decoder, unprovable decision links and offline continuity limit follow the developer-approved corrections above.
