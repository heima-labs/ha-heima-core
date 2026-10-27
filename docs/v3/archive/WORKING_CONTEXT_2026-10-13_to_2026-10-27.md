# V3 implementation working context

> Latest Layer-0 prerequisite — 2026-10-26: staged in-process history
> windows now receive a typed continuity/retention verdict from explicit
> process and exact-stream evidence; see final checkpoint and
> `testing/C1_HISTORY_WINDOW_COVERAGE.md`.

> Latest CA4-159 prerequisite — 2026-10-26: a generation-fenced event
> cycle ingress now checks exact claims before shared order allocation,
> buffer append and ordered delivery; see final checkpoint and
> `testing/C1_CA4159_EVENT_CYCLE_INGRESS.md`.

> Latest manual-control event prerequisite — 2026-10-26: a cycle-bound
> producer materializes the exact redacted `actuator.manual_control` fact
> from caller-verified edges and deduplicates only its edge-id family; see
> final checkpoint and `testing/C1_MANUAL_CONTROL_EVENT.md`.

> Latest normalized Actuator observation prerequisite — 2026-10-26:
> process-local canonical channel snapshots mint per-channel edge epochs,
> revisions and ids only for physical changes; see final checkpoint and
> `testing/C1_ACTUATOR_OBSERVATION_EDGE.md`.

> Latest Layer-0 prerequisite — 2026-10-26: staged short-term history
> requirements now capture exact buffer slices at the cycle barrier using
> explicit coverage verdicts; see final checkpoint and
> `testing/C1_FROZEN_HISTORY_BUFFER_CAPTURE.md`.

> Latest CA4-159 declaration — 2026-10-26: the composed candidate now
> includes `system.health` at casa under the Layer-6 core owner; see final
> checkpoint and `testing/C1_CA4159_SYSTEM_HEALTH_EVENT_DECLARATION.md`.

> Latest Layer-0 prerequisite — 2026-10-26: exact stream buffer requirements
> now compose into immutable per-stream effective horizons shared by state,
> event and live-history staging; see final checkpoint and
> `testing/C1_BUFFER_REQUIREMENT_STAGING.md`.

> Latest Layer-0 prerequisite — 2026-10-26: exact event occurrences now
> retain in a bounded in-memory buffer with an open-start window; see final
> checkpoint and `testing/C1_EVENT_OCCURRENCE_BUFFER.md`.

> Latest Layer-0 prerequisite — 2026-10-26: consumer-scoped frozen history
> projection validates barrier captures and returns only declared slices;
> see final checkpoint and `testing/C1_FROZEN_HISTORY_VIEW_PROJECTION.md`.

> Latest CA4-159 prerequisite — 2026-10-26: exact event claim admission
> guard and bounded in-memory producer diagnostics are implemented; see
> final checkpoint and `testing/C1_CA4159_EVENT_CLAIM_ADMISSION.md`.

> Latest Layer-3/Layer-0 prerequisite — 2026-10-26: live causal features
> now derive exact bounded `HistoryViewRequirement`s from one staged binding;
> see final checkpoint and `testing/C1_LAYER3_LIVE_HISTORY_REQUIREMENTS.md`.

> Latest Layer-0 prerequisite — 2026-10-26: `HistoryViewRequirement`
> declarations now stage against exact producer streams and caller-supplied
> effective retained horizons; see final checkpoint and
> `testing/C1_HISTORY_VIEW_REQUIREMENT_STAGING.md`.

> Latest Layer-3 prerequisite — 2026-10-26: staged SampleBinding declarations
> now have cross-feature name and anchor/outcome shape checks; see final
> checkpoint and `testing/C1_LAYER3_SAMPLE_BINDING_SHAPE.md`.

> Latest Layer-3 prerequisites — 2026-10-26: causal aggregate and sequence
> feature declarations now stage against exact state/event claims with
> aggregate value-kind checks and explicit sequence bounds; see final
> checkpoint and their two testing evidence records.

> Latest Layer-3 prerequisite — 2026-10-26: TimeToEventOutcome now stages
> against a CA4-159 exact event source with a positive horizon and detached
> filters; see final checkpoint and
> `testing/C1_LAYER3_TIME_TO_EVENT_OUTCOME_STAGING.md`.

> Latest C1/Layer-3 block — 2026-10-26: CA4-159 exact event declarations,
> Actuator room derivation, event FactSlot staging and breaking dependency
> comparison are implemented; see final checkpoint and the two CA4-159
> evidence records. Live event append enforcement remains open.

> Latest Layer-3 prerequisite — 2026-10-26: state transition anchors now
> resolve exact state claims and freeze optional EvidenceValue filters; see
> final checkpoint and `testing/C1_LAYER3_STATE_TRANSITION_ANCHOR_STAGING.md`.

> Latest Layer-3 prerequisite — 2026-10-26: behavior/physical learner
> classification now follows CA4-123's exact person-related input list and
> excludes anchor-only slots; see final checkpoint and
> `testing/C1_LAYER3_HOUSEHOLD_CONTEXT_CLASSIFICATION.md`.

> Latest Layer-3 prerequisite — 2026-10-26: a future state fraction outcome
> now stages against an exact typed state claim and closed qualifying-value
> subset; see final checkpoint and
> `testing/C1_LAYER3_FUTURE_FRACTION_OUTCOME_STAGING.md`.

> Latest Layer-3 prerequisite — 2026-10-26: IntervalAnchor staging now
> enforces the five-minute slow-path floor; see final checkpoint and
> `testing/C1_LAYER3_INTERVAL_ANCHOR_STAGING.md`.

> Latest Layer-3 prerequisites — 2026-10-26: bounded canonical JSON objects
> and exact state PointOutcome staging are implemented; see final checkpoint
> and the two new Layer-3 evidence records.

> Latest C1 block — 2026-10-25: CA4-158 core household producers now carry
> versioned semantic signatures through candidate staging, exact consumer
> impact and the strict Layer-2 archive. See final checkpoint and
> `testing/C1_CA4158_CORE_IMPACT_INTEGRATION.md`.

> Latest Layer-3 prerequisite — 2026-10-25: named AsOfStateFeature declarations
> now stage against exact state slots, with validated result constructors;
> see final checkpoint and `testing/C1_LAYER3_ASOF_FEATURE_STAGING.md`.

> Latest C1/Layer-3 prerequisite — 2026-10-25: a typed FactSlot now resolves
> exact state sources against composed claims; event sources still need an
> owner-staged exact location inventory. See final checkpoint and
> `testing/C1_LEARNING_FACT_SLOT.md`.

> Latest C1 block — 2026-10-25: the Layer-2 dependency delta now marks exact
> Fusion output sources with transitive semantic impact for external consumer
> classification; see final checkpoint and
> `testing/C1_LAYER2_TRANSITIVE_FACT_IMPACT.md`.

> Latest C1 block — 2026-10-25: exact Sensor/Fusion producer signatures and
> canonical per-consumer impact aggregation are staged as separate pure
> prerequisites; see final checkpoint and the two C1 evidence records.

> Latest C1 block — 2026-10-25: exact declared fact-consumer bindings now have
> a pure Layer-0 impact classifier for missing producers, changed value
> contracts and execution semantics; see final checkpoint and
> `testing/C1_FACT_CONSUMER_IMPACT.md`.

> Latest C1 prerequisite — 2026-10-24: archived Layer-2 Actuators now decode
> to typed declarations and restage to the CA4-151 Recovery membership;
> see final checkpoint and `testing/C1_ACTUATOR_ARCHIVE_DECODE.md`.

> Latest C1 prerequisite — 2026-10-24: archived Layer-2 Person and declared
> context records now decode to typed declarations for fresh HA restaging;
> see final checkpoint and `testing/C1_CONTEXT_ARCHIVE_DECODE.md`.

> Latest C1 prerequisite — 2026-10-24: archived spatial Layer-2 declarations
> now decode to typed Room/Zone/role/Opening records for fresh restaging;
> see final checkpoint and `testing/C1_SPATIAL_ARCHIVE_DECODE.md`.

> Latest C1 prerequisite — 2026-10-24: the reviewed composed SQL command
> now uses matched settlement through the shared writer host; see final
> checkpoint and `testing/C1_COMPOSED_WRITER_HANDOFF.md`.

> Latest C1 prerequisite — 2026-10-24: the persisted Layer-2 archive now
> has a strict canonical envelope reader; typed bootstrap restaging remains;
> see final checkpoint and `testing/C1_LAYER2_ARCHIVE_ENVELOPE.md`.

> Latest C1 prerequisite — 2026-10-24: the composed SQL write now verifies
> preview freshness and reviewed impact inside its transaction, preserving
> exact no-op replay; see final checkpoint and
> `testing/C1_CONFIRMED_COMPOSED_SQL.md`.

> Latest C1 prerequisite — 2026-10-24: impact confirmation now has a pure
> freshness/fingerprint guard, still awaiting authenticated commit wiring;
> see final checkpoint and `testing/C1_IMPACT_CONFIRMATION_GUARD.md`.

> Latest C1 prerequisite — 2026-10-24: a pure composed impact record now
> binds base generation, five candidate fingerprints and ordered consumer
> causes; see final checkpoint and `testing/C1_COMPOSED_IMPACT_RECORD.md`.

> Latest C1 prerequisite — 2026-10-24: a new Fusion cycle owner now installs
> retained cutover state once before evaluation, with generation checks;
> see final checkpoint and `testing/C1_FUSION_CUTOVER_INSTALL.md`.

> Latest C1 prerequisite — 2026-10-24: the persisted Layer-2 definition is
> now checked against its SHA-256 fingerprint on history read; see final
> checkpoint and `testing/C1_LAYER2_READ_DIGEST.md`.

> Latest C1 prerequisite — 2026-10-24: a validated Layer-2 candidate now
> stages an exact durable layer record whose fingerprint binds its bytes;
> see final checkpoint and `testing/C1_LAYER2_DURABLE_RECORD.md`.

> Latest C1 prerequisite — 2026-10-24: a validated Layer-2 candidate now
> retains canonical definition bytes and a full SHA-256 fingerprint distinct
> from producer semantics; see final checkpoint and
> `testing/C1_REGISTRY_DEFINITION_FINGERPRINT.md`.

> Latest C1 prerequisite — 2026-10-24: a serial Fusion cutover adapter now
> cancels changed jobs and rebases/rearms retained runtime state per plan;
> see final checkpoint and `testing/C1_FUSION_CUTOVER_APPLY.md`.

> Latest C1 prerequisite — 2026-10-24: retained Fusion elapsed deadlines
> can be rearmed under the new generation without extending due time;
> see final checkpoint and `testing/C1_FUSION_CUTOVER_REARM.md`.

> Latest C1 prerequisite — 2026-10-24: unchanged Fusion dwell/grace state
> can be rebased to a new generation without extending its deadline or
> accepting an old callback; see final checkpoint and
> `testing/C1_FUSION_STABILITY_REBASE.md`.

> Latest C1 prerequisite — 2026-10-24: a pure Layer-2 cutover plan now
> declares previous-cycle self-memory and selects Fusion reset/retention and
> old timer cancellation; see final checkpoint and
> `testing/C1_LAYER2_CUTOVER_PLAN.md`.

> Latest C1 prerequisite — 2026-10-24: a pure Layer-2 candidate delta now
> propagates producer changes through current-cycle Fusion dependencies and
> identifies rewrite/terminal addresses; see final checkpoint and
> `testing/C1_LAYER2_IMPACT_DELTA.md`.

> Latest C1 prerequisite — 2026-10-24: Sensor staging now exposes resolved
> execution semantic fingerprints, including unit-conversion versions and
> spatial coverage; see final checkpoint and
> `testing/C1_SENSOR_SEMANTIC_FINGERPRINT.md`.

> Latest C1 prerequisite — 2026-10-24: Fusion staging now exposes a
> resolved semantic fingerprint for each rule, including scope, strategy,
> stability and Formula version; see final checkpoint and
> `testing/C1_FUSION_SEMANTIC_FINGERPRINT.md`.

> Latest C1 prerequisite — 2026-10-24: staged Person and Actuator inventories
> now expose immutable semantic fingerprint maps for future impact comparison;
> see final checkpoint and `testing/C1_PERSON_ACTUATOR_FINGERPRINTS.md`.

> Latest C1 prerequisite — 2026-10-24: one candidate staging pass now joins
> the Layer-2 registries, core context claims and frozen Recovery handoff;
> see final checkpoint and `testing/C1_REGISTRY_CANDIDATE.md`. Active
> generation and Formula claim/unit validation remain open.

> Latest C1 prerequisite — 2026-10-24: declaration SQL commands now use a
> matched writer-host settlement before returning a result; see final
> checkpoint and `testing/C1_DECLARATION_WRITER.md`. HA websocket ingress and
> runtime publication remain.

> Latest C1 prerequisite — 2026-10-24: SQLite declaration audit now provides
> atomic revision checks, exact operation-id retries and restart reads; see
> final checkpoint and `testing/C1_DECLARATION_SQLITE.md`. Writer-host and
> authenticated websocket command wiring remain.

> Latest C1 prerequisite — 2026-10-24: backend admission prepares panel
> household declarations and revision-checked ends from authenticated roles;
> see final checkpoint and `testing/C1_DECLARATION_COMMANDS.md`.
> Persistence, operation-id idempotency and HA websocket ingress remain.

> Latest C1 prerequisite — 2026-10-23: the zero-tracked household claim now
> has a generation-fenced unavailable-fact builder and internal diagnostic;
> see final checkpoint and `testing/C1_INITIAL_UNAVAILABLE_PRESENCE.md`.
> Lifecycle admission at activation remains to be wired.

> Latest C1 prerequisite — 2026-10-23: core-derived Person Sensors and the
> tracked-resident `presence.household` Fusion now stage together; the
> zero-tracked case reserves its claim with no rule. See final checkpoint and
> `testing/C1_PERSON_PRODUCERS.md`. Activation's unavailable fact/diagnostic,
> HA registry adapter and full generation composer remain. The numeric Formula
> claim-context decision awaits Claude; planning stays read only.

> Latest C1 prerequisite — 2026-10-23: unrepresentable Fusion deadline
> replacement now settles to no pending state while canceling the withdrawn
> old timer and preserving the token counter; see final checkpoint and
> `testing/C1_FUSION_DEADLINE_SETTLEMENT.md`.

> Latest C1 prerequisite — 2026-10-23: one Fusion rule now prepares its
> fresh candidate and stability decision from live inputs and the last
> committed output; see final checkpoint and `testing/C1_FUSION_RULE_STEP.md`.

> Latest C1 prerequisite — 2026-10-23: unavailable Fusion inputs now use
> matching active-generation Sensor/Fusion producer ports without publication;
> see final checkpoint and `testing/C1_FUSION_UNAVAILABLE_FALLBACK.md`.

> Latest C1 prerequisite — 2026-10-23: Fusion current and previous-cycle
> reads now bind to the state coordinator and sealed prior snapshot through
> validated exact state keys; see final checkpoint and
> `testing/C1_FUSION_LIVE_INPUT_VIEWS.md`.

> Latest C1 prerequisite — 2026-10-23: Fusion input resolution now separates
> current facts from sealed previous-cycle self-memory and preserves unavailable
> positions; see final checkpoint and `testing/C1_FUSION_INPUT_RESOLUTION.md`.

> Latest C1 prerequisite — 2026-10-23: the state coordinator now admits
> generation-fenced variable-route analyzer outputs with ordinary state
> comparison and append order; see final checkpoint and
> `testing/C1_VARIABLE_ROUTE_ADMISSION.md`.

> Latest C1 prerequisite — 2026-10-23: Fusion staging now freezes each
> rule's same-cycle downstream recomputation order for targeted deadline
> callbacks; see final checkpoint and `testing/C1_FUSION_TARGETED_DAG_ORDER.md`.

> Latest C1 prerequisite — 2026-10-23: Fusion dwell/grace deadline intents
> now arm Layer-0 elapsed `AtJob`s with captured generation/token callbacks;
> see final checkpoint and `testing/C1_FUSION_DEADLINE_ATJOB.md`.

> Latest C1 prerequisite — 2026-10-23: pure Fusion dwell and unavailable
> grace transitions now carry generation/token deadlines; see final checkpoint
> and `testing/C1_FUSION_STABILITY_RUNTIME.md`. The user requested a Claude
> analysis prompt for the numeric Formula unit-claim gap; planning remains
> untouched and no contract decision has been made.

> Latest C1 prerequisite — 2026-10-23: one resolved Fusion rule now builds
> an analyzer `HouseFact` from generic or version-matched Formula evaluation,
> source route and an active-generation port; see final checkpoint and
> `testing/C1_FUSION_FACT_COMPOSITION.md`.

> Latest C1/A4 prerequisite — 2026-10-23: variable-route analyzer facts now
> use an installed-generation-fenced producer port; see final checkpoint
> and `testing/C1_VARIABLE_ROUTE_PRODUCER.md`.

> C1/Layer-1 correction — 2026-10-23: confidence calculations now use
> central Layer-1 functions shared by Fusion and Formula; see final checkpoint
> and `testing/L1_CENTRAL_CONFIDENCE.md`.

> Latest C1 prerequisite — 2026-10-23: Fusion route fingerprints now use
> selected/considered FactRefs and stable source fingerprints; see final
> checkpoint and `testing/C1_FUSION_ROUTE_FINGERPRINT.md`.

> Latest C1 prerequisite — 2026-10-23: the four generic Fusion strategies now
> have a pure same-cycle evaluator for availability, votes and confidence;
> see final checkpoint and `testing/C1_GENERIC_FUSION_EVALUATION.md`.

> Latest C1 prerequisite — 2026-10-23: the pure Formula result boundary now
> checks available-input floor, ordered inputs, result variants, confidence
> and payload validity; see final checkpoint and
> `testing/C1_FORMULA_RESULT_BOUNDARY.md`. Fusion cycle integration and core
> numeric/environmental formulas remain.

> Latest C1 prerequisite — 2026-10-23: Fusion staging now resolves each
> Formula against the frozen core registry, compiles immutable configuration,
> validates exact previous-cycle self-memory and the core destination rule;
> see final checkpoint and `testing/C1_FORMULA_FUSION_BINDING.md`. Required
> core formulas, runtime compute and complete RegistryGeneration remain.

> Latest C1 prerequisite — 2026-10-23: a frozen core Formula catalog and
> bounded immutable configuration boundary are verified; see final checkpoint
> and `testing/C1_FORMULA_REGISTRY_CORE.md`. Fusion binding and core formulas
> remain.

> C1 correction — 2026-10-23: Actuator staging now excludes live HA fallback
> names from uniqueness checks per Layer 2 §2.7; see final checkpoint and
> `testing/C1_ACTUATOR_CANDIDATE.md` addendum.

> Latest C1 candidate — 2026-10-23: Fusion stability shapes and cumulative
> direction-specific path summaries are staged; see final checkpoint and
> `testing/C1_FUSION_STABILITY_PATHS.md`. Runtime dwell/grace and formulas
> remain.

> Latest C1 candidate — 2026-10-23: non-formula Fusion output claims and
> current-cycle DAG order are staged; see final checkpoint and
> `testing/C1_FUSION_DEPENDENCY_CANDIDATE.md`. Formula, stability and full
> generation composition remain.

> Latest C1 candidate — 2026-10-23: Actuator spatial/channel staging now
> resolves frozen Recovery identities; see final checkpoint and
> `testing/C1_ACTUATOR_CANDIDATE.md`. Fusion and full generation composition
> remain, and no candidate is activated.

> Latest B1 prerequisite — 2026-10-23: async calendar startup/change/boundary
> refresh and a real `CalendarEntity` lab probe now pass; see final checkpoint
> and `testing/B1_CALENDAR_REFRESH_LIFECYCLE.md`. Active generation and D1
> producer accounting remain separate gates.

> Latest B1 prerequisite — 2026-10-23: HA `calendar.get_events` now refreshes
> the Layer-0 timeline asynchronously through a shape-checked adapter; see
> final checkpoint and `testing/B1_HA_CALENDAR_PROVIDER.md`. Change/boundary
> scheduling and a live calendar probe remain.

> Latest B1 prerequisite — 2026-10-23: the calendar `active_now` result is
> frozen per Sensor cycle and consumed by `HASensorReader`; see final checkpoint
> and `testing/B1_CALENDAR_SENSOR_VIEW.md`. HA provider refresh remains.

> Latest B1 prerequisite — 2026-10-23: Layer-0 calendar timeline core now
> normalizes raw HA windows and distinguishes ready/failed snapshots; see
> final checkpoint and `testing/B1_CALENDAR_TIMELINE.md`. Provider refresh
> and Sensor `active_now` binding remain.

> Latest B1 implementation — 2026-10-23: a staged Sensor now yields a
> source-stamped `HouseFact` through pinned cycle admission and inline
> forwarding. The isolated HA 2026.6.3 lab passed the real-State fact probe;
> see final checkpoint and `testing/B1_SENSOR_ADMISSION.md`.

> Latest B1 implementation — 2026-10-23: `HASensorReader` now extracts one
> current State/attribute or pre-DAG calendar input and passes HA report
> metadata to the pure assessment; see final checkpoint and
> `testing/B1_HA_SENSOR_READER.md`. Actual HA State proof remains.

> Current work — 2026-10-23: after A4 mechanism closure, advancing the
> A1/B1/C1/C3/D1 dependency chain. The first B1 Sensor availability
> assessment is verified; see the final checkpoint and
> `testing/B1_SENSOR_ASSESSMENT.md`. No full HA intake is claimed.

> A4 Phase-A mechanism status — 2026-10-23: complete within the isolated
> Layer-0/1 scope of `DEVELOPMENT_PLAN.md`; see
> `testing/A4_MECHANISM_CLOSURE.md`. The older checkpoint notes saying A4
> remains incomplete predate this closure. M1 and live HA behavior still
> require the named A1/B1/C1/C3/D1 and phase-D producer gates.

> Latest implementation — 2026-10-23: A4 Recovery reconciliation now rejects
> a frozen view captured before either owner changes generation; see the
> final checkpoint and `testing/A4_RECOVERY_CYCLE_BOUNDARY.md` addendum.

> Latest implementation — 2026-10-23: A4 orderly stop now awaits Recovery
> checkpoint cadence closure before freezing producer accounting; see the
> final checkpoint and `testing/A4_HA_ORDERLY_STOP.md` addendum.

> Latest implementation — 2026-10-22: A4 Recovery baseline traversal is
> deferred to the one normal cycle with a pending reconciliation episode;
> see final checkpoint and the addendum in
> `testing/A4_RECOVERY_CYCLE_BOUNDARY.md`.

> Latest implementation — 2026-10-22: A4 HA cycle boundary now freezes only
> settled, generation-safe recovery targets and immediately checkpoints a
> return to normal; see final checkpoint and
> `testing/A4_RECOVERY_CYCLE_BOUNDARY.md`.

> Latest implementation — 2026-10-22: A4 bootstrap now closes every prior-run
> open confirmation through serialized immediate checkpoints with exact retry;
> see final checkpoint and the addendum in
> `testing/A4_RECOVERY_BOOTSTRAP_COMPOSITION.md`.

> Latest implementation — 2026-10-22: A4 bootstrap composes its cycle,
> checkpoint, target and confirmation owners from one validated C1 handoff
> and durable trace; see final checkpoint and
> `testing/A4_RECOVERY_BOOTSTRAP_COMPOSITION.md`.

> Latest implementation — 2026-10-22: A4 HA bootstrap now reads critical
> checkpoint, recovery targets and confirmation audit in one read-only worker
> transaction; see final checkpoint and `testing/A4_RECOVERY_BOOTSTRAP_READ.md`.

> Latest implementation — 2026-10-22: A4 confirmation checkpoints retain
> committed occurrences and approved-dispatch tokens across a cancelled HA
> wait until the caller acknowledges the handoff; see final checkpoint and
> `testing/A4_RECOVERY_CHECKPOINT_SERIALIZATION.md` addendum.

> Latest implementation — 2026-10-22: A4 immediate checkpoints now preserve
> generation cutover target invalidation across consecutive cutovers; see the
> final checkpoint and `testing/A4_LIVE_RECOVERY_SET_CUTOVER.md` addendum.

> Latest implementation — 2026-10-22: A4/C1 committed-generation Recovery
> cutover now pushes one frozen set to cycle, target and checkpoint owners;
> see final checkpoint and `testing/A4_C1_RECOVERY_GENERATION_CUTOVER.md`.

> Latest implementation — 2026-10-22: C1's narrow Recovery generation
> handoff now composes the pushed set and active channel identities from
> validated Sensor and resolved Actuator channel inputs; see final checkpoint
> and `testing/C1_RECOVERY_GENERATION_HANDOFF.md`.

> Latest implementation — 2026-10-22: A4 checkpoint owner now accepts a
> settled live `RecoveryObservationSet` cutover and drops incompatible target
> snapshots; see final checkpoint and
> `testing/A4_LIVE_RECOVERY_SET_CUTOVER.md`.

> Latest implementation — 2026-10-22: A4 checkpoint cadence orderly close
> now drains active immediate writes before SQLite shutdown; see final
> checkpoint and the addendum in
> `testing/A4_RECOVERY_CHECKPOINT_SERIALIZATION.md`.

> Latest implementation — 2026-10-22: A4 periodic/immediate Recovery
> checkpoint writes share a serialized HA boundary and preserve confirmation
> retry ownership; see final checkpoint and
> `testing/A4_RECOVERY_CHECKPOINT_SERIALIZATION.md`.

> Latest implementation — 2026-10-22: A4 meaningful-event to result-commit
> process timing adapter added; see final checkpoint and
> `testing/A4_CYCLE_RESOURCE_TIMING.md`. Active HA evaluator calls remain.

> Latest implementation — 2026-10-22: A4 slow-path resource health
> publication now updates the retry-queue budget and hands the same snapshot
> to a Layer-8 projection port; see final checkpoint and
> `testing/A4_RESOURCE_HEALTH_PUBLICATION.md`.

> Latest implementation — 2026-10-22: A4 Layer-0 runtime resource health
> sampling and cgroup-v2/portable probe added; see final checkpoint and
> `testing/A4_RUNTIME_RESOURCE_HEALTH.md`. Active cycle timing and health
> publication handoffs remain.

> Latest implementation — 2026-10-22: A4 generic response ingress and
> post-checkpoint declaration/withdrawal added; see final checkpoint and
> `testing/A4_RESPONSE_INGRESS.md`. Active HA authentication and Layer-6
> delivery connection still require composed generations.

> Latest implementation — 2026-10-22: A4 combined §7.3 immediate
> critical-snapshot and confirmation transaction added; see final checkpoint
> and `testing/A4_IMMEDIATE_RECOVERY_CHECKPOINT.md`. Live HA cycle calls,
> ingress, proposal producer and Layer-6 delivery remain.

> Latest implementation — 2026-10-22: A4 process-local recovery confirmation
> owner, SQL audit partition, immediate matched writer gate and occurrences
> added; see final checkpoint and `testing/A4_RECOVERY_CONFIRMATION.md`.
> Combined §7.3 immediate snapshot, common response ingress, Layer-5 proposal
> producer, Layer-6 delivery and active HA cycle wiring remain.

> Latest implementation — 2026-10-22: A4 coalesced target owner and atomic
> target checkpoint partition added; see final checkpoint and
> `testing/A4_RECOVERY_TARGET_CHECKPOINT.md`. Confirmation and immediate
> trigger lifecycle remain.

> Latest implementation — 2026-10-22: typed frozen Recovery view and
> cycle-barrier capture added; see final checkpoint and
> `testing/A4_FROZEN_RECOVERY_VIEW.md`. Durable targets, confirmation
> partition and live cycle wiring remain.

> Latest implementation — 2026-10-22: CA4-151/152 intake, first-read
> counters and episode composition added; see final checkpoint and
> `testing/A4_RECOVERY_CYCLE_INTAKE.md`. C1 producer and A4 cycle-barrier
> composition remain.

> Latest implementation — 2026-10-22: CA4-151/152 A4 episode/state owner
> added against planning `0ca57a3`; see final checkpoint and
> `testing/A4_RECOVERY_EPISODE.md`. Its producer inputs and cycle barrier
> still need composition.

> Latest contract reconciliation — 2026-10-22: planning `0ca57a3` resolves
> CA4-151/152. The A4/C1 table at the end supersedes the earlier audit's
> pending-precedence note. This is a documentation checkpoint, not a claim
> that the complete lifecycle or generation composer exists.

> Latest checkpoint — 2026-10-22: A4 HA orderly-stop coordinator added;
> see final checkpoint and `testing/A4_HA_ORDERLY_STOP.md`. The active
> producer ports remain incomplete until B1/C3/D1.

> Latest checkpoint — 2026-10-22: A4 generation-matched, single-use
> `previous_cycle` pre-hydration mechanism added; see final checkpoint and
> `testing/A4_PREVIOUS_CYCLE_PREHYDRATION.md`.

> Latest checkpoint — 2026-10-22: A4 clean-marker SQLite process-kill
> boundary tests added; see final checkpoint and
> `testing/A4_CLEAN_MARKER_CONSUMPTION.md`.

> Latest checkpoint — 2026-10-22: A4 single-use clean marker and atomic
> startup consumption added; see final checkpoint and
> `testing/A4_CLEAN_MARKER_CONSUMPTION.md`. Value pre-hydration remains.

> Latest checkpoint — 2026-10-22: A4 clock and accounted watermark
> recurrence added; see final checkpoint and
> `testing/A4_CLOCK_WATERMARK_RECURRENCE.md`. No producer completeness
> is asserted without a validated active generation.

> Latest checkpoint — 2026-10-22: the A4 system 60-second clock recurrence
> and cycle-tick gap handoff are added; see final checkpoint and
> `testing/A4_CLOCK_RECURRENCE.md`. Accounted watermark extension,
> clean-marker lifecycle, orderly stop and recovery remain.

> Latest checkpoint — 2026-10-22: A4 clock-gap boundary owner added; see
> final checkpoint and `testing/A4_CLOCK_GAP_OWNER.md`. The HA recurrence,
> clean marker, orderly lifecycle and recovery remain.

> Latest checkpoint — 2026-10-22: A4 Layer-0/1 cycle lease added; see final
> checkpoint and `testing/A4_CYCLE_RUNNER.md`. It does not claim complete
> HA intake or durable history. Clean-marker startup/stop, clock continuity,
> recovery and periodic recurrence remain.

> Latest checkpoint — 2026-10-22: A4 previous-cycle snapshot mechanism
> added against planning `23d3e9d`; see final checkpoint and
> `testing/A4_PREVIOUS_CYCLE.md`. Runner, clean-marker pre-hydration,
> clock/stop lifecycle and recovery remain.

> Latest checkpoint — 2026-10-22: A4 HA history maintenance boundary
> added after the read boundary. See final checkpoint and
> `testing/A4_HA_HISTORY_MAINTENANCE.md`. Recurrence, exact producer
> accounting, source-age emission and live HA wiring remain.

> Latest checkpoint — 2026-10-22: A4 HA historical read boundary added
> against clean planning `23d3e9d`. See final checkpoint and
> `testing/A4_HA_HISTORY_READ.md`. The remaining A4 producer inventory,
> recurrence, source-age, maintenance and live wiring follow.

> Latest checkpoint — 2026-10-17: hard-crash startup interruption opening and
> matched writer gate added. See final checkpoint and
> `testing/PROCESS_INTERRUPTION_STARTUP.md`. Fresh-intake closure, orderly stop,
> historical read wiring and loss/watermark composition remain next.

> Latest checkpoint — 2026-10-17: matched CA4-117 close/open sequence composed
> from one complete snapshot, queue cut and SQLite writer settlement. See final
> checkpoint and `testing/GLOBAL_CLOSURE_SEQUENCE.md`. Startup interruption,
> live HA wiring and complete loss/watermark accounting remain next.

> Latest checkpoint — 2026-10-17: CA4-117 append cut implemented in the fact
> queue and tested with a held SQLite closure COMMIT. See final checkpoint and
> `testing/GLOBAL_CLOSURE_CUT.md`. Full producer/HA composition and restart
> coverage remain pending.

## Task scope — critical review and matched accounting inventory, 2026-10-16

Review the committed Layer 0/1 foundation against current planning, then build a
compact coordinator-owned inventory for accepted fact, independent-audit and
continuity/loss obligations. Resolve inventory entries only from an exact writer
attempt/completion whose trusted SQL callback returned the same membership before
COMMIT. Keep historical completeness gated on an explicit full producer inventory;
do not infer it from fact append ordinals or a successful SQLite transaction alone.
Review and test the slice before committing. No HA lifecycle, recovery or schema
change is authorized by this accounting slice.

> Latest implementation — 2026-10-16: critical review and compact matched
> accounting inventory completed and verified; see the final checkpoint below and
> testing/LAYER01_REVIEW_ACCOUNTING.md. Full V3 suite 2,248 passed. Real SQL
> composition, producer completeness and HA lifecycle remain next.

> Standing developer instruction (2026-10-16): commit every completed, verified code block, with tests/evidence/handoff, before ending the task. No repeated commit approval is needed. Push/merge/deploy remain separate.

> Latest decision — 2026-10-16: developer accepts mass eviction as a known,
> nonblocking project limitation. Keep the current implementation; do not optimize
> mass removal further now. Measure duration/frequency during HA and slower-hardware
> integration tests; revisit on observed operational delays. This supersedes the
> earlier mass-eviction gate. No latency threshold or Pi certification is implied.

> Latest implementation — 2026-10-16: dedicated SQLite worker and matched
> settlement, parent `5397c0c`, committed with this checkpoint (use Git for hash).
> Read testing/WRITER_HOST.md and WRITER_HOST_MUTANTS.md. Full suite 2,236 passed.
> One active request, shielded waits, explicit retry after failure, CA4-110 outcomes
> from current owner retention. Complete accounting inventory/HA lifecycle remain next.

> Previous implementation — 2026-10-16: accounted continuity watermark SQL,
> parent `86f3542`, committed with this checkpoint (use Git for hash). Read
> testing/SQLITE_CONTINUITY_WATERMARK.md and its mutant review. Full suite 2,198 passed.
> SQL advances only from explicit complete-prefix proof, never regresses, and exposes
> exact replay as no-op. Trusted inventory/receipts and common writer host remain next.

> Previous implementation — 2026-10-16: approved incremental overflow indexes implemented
> and verified on parent `e1c6de4`; committed with this checkpoint (use Git for hash).
> Read testing/INCREMENTAL_OVERFLOW.md and its mutant review. Full suite 2,156 passed.
> Repeated 32 MiB saturation: ~0.031 ms per admission; mass budget shrink still costs
> ~307 ms locally. The subsequent approved decision accepts this known limitation.

> Previous review — 2026-10-16, code HEAD `e1c6de4`: confirmed P1 in synchronous
> overflow admission (~2.87 s per event at the 32 MiB queue budget on this arm64 host).
> Read testing/CRITICAL_REVIEW_20261016_PERSISTENCE.md and the final WORKING_CONTEXT
> checkpoint for the pre-fix measurements. The incremental checkpoint above
> supersedes its pending-work state; mass-eviction latency remains open.

> Previous implementation checkpoint — 2026-10-16: full-cycle append sealing/loss-free composition
> committed with this checkpoint (use Git for hash), parent `f1f561e`.
> Planning `907fdf2` clean/read-only. Read testing/CYCLE_SEAL.md and CYCLE_SEAL_MUTANTS.md.
> This is an allocator completion boundary, not HA intake/forwarding/durability proof.
> Independent audit/continuity/loss accounting and writer host/live wiring remain pending.

> **Current state — 2026-10-15, CA4-101:** CronEntry is interval-only. Use
> next_weekly_occurrence(pattern,now,zone) for civil occurrences, not plan_weekly_job.
> Weekly identity is resolved at the L5 activation; do not build a generic weekly
> lifecycle. The last checkpoint below supersedes historical state/next-action notes.

Update this file at the end of every bounded task and before yielding on an unfinished task.
Keep verified state and distinguish user-approved decisions from proposals. Newer user
instructions override the next action below.

## Verified state — 2026-10-14

- Implementation workspace: `ha-heima-component-v3-implementation`, branch
  `feat/v3-implementation`, branched from planning `0063da4`; the previous instruction commit is `6fe67b8`.
  The current environment/tooling files are included in the developer-requested commit;
  use `git log -1` and status for the latest revision each session.
  Payload/codec, temporal contracts and review fix are committed as `e3e4314`.
  AtJob dispatcher/delayed-callback tests are committed as `be83856`.
  Guarded asyncio adapter/tests are committed as `beaac58`.
  Cycle-clock/classification code and tests are local, not committed.
  No HouseFact assembly, HA runtime adapter, storage or deployment exists here.
  The dedicated native Python/test-tool environment is ready; its probes ran in /private/tmp.
- Authoritative specs: sibling `../ha-heima-component-v3-planning`, branch
  `feat/v3-planning`, CA4-70 progressive recovery committed as `f84d4e7`; latest planning HEAD
  checked for this task is `d58431c` (clean), including CA4-98/99. Its Layer 0–6 specs supersede this checkout's older copies.
  Layer 8 is now authoritative too (`5f4cf1b`, registered in contract_registry); Layer 7 remains separate. Recheck HEAD,
  status and current contracts each session because another session is developing specs.
- Planning structural check rerun on 2026-10-14: 8 authoritative layers, 128 mapped
  contracts, 96 CA4 issues, 0 open, 72 reviewed slices. This is structural evidence,
  not runtime validation. Older checkpoints below are historical; the latest Layer 0/1
  synchronization supersedes their reaction.decision event model.
- The inherited V2 component, tests, operational scripts, workflows and obsolete tool configs have been removed from this worktree; V2 remains in its original workspace/history. V3 is a clean
  start with no V2 migration; protect V3 public contracts once introduced.
- CT-4 still has an implementation release gate for frozen numerical calibration and
  reproducible evidence before automatic comfort-trajectory action.
- Previously pending instructions/readiness were committed as `6fe67b8`. The requested
  subsequent environment commit establishes `.venv-v3`/`.python-v3` ignores, the pinned tooling
  requirements, dedicated V3 configs and `TEST_ENVIRONMENT.md`, plus handoff updates.
  Runtime directories are local artifacts, not Git content.

## Current task and approved decisions

The developer requested the three readiness points in order, one at a time. Point 1
is complete: Python 3.14.5 aligned with HA's minimum and running natively arm64 on the
Apple M1; tooling dependencies are pinned with hashes and verified by local probes.
The initial Intel/Rosetta venv was retired to /private/tmp after the user's correction.
The native runtime is workspace-local (uv 0.13.0/CPython standalone), avoiding a global
Homebrew update. Point 2 is now approved and prepared: build the V3 integration
from scratch in this worktree, keeping V2 in its own workspace/history as reference.
Small pure V2 functions may be assessed individually; no V2 runtime dependency.
The approved package groups are empty packages with an inert parent initializer,
so real qualified imports need no test-only namespace shim. The first pure payload/codec
behavior is now implemented and verified below; no HA lifecycle adapter exists.

- Package boundary approved: `custom_components/heima/v3/` with `contracts/`, `runtime/`,
  `storage/`, `adapters/ha/`. Domain contracts contain no Home Assistant imports. Individual
  classes, filenames and future-layer scaffolding remain undecided.
- SQLite approved, in one local V3 database separate from V2, with one serialized writer
  outside the HA event loop. Approved transaction units: end-of-cycle facts plus
  `CycleCommitMarker`; notification `ready` plus its audit fact; composed configuration
  generation. Qualified `reaction.follow_up` preparation waits for its durable result.
- WAL with `synchronous=FULL` and SQLite's backup API are the agreed starting design,
  subject to performance/crash verification. Schema, checkpoint cadence, queue data
  structures and worker implementation are not yet fixed. Verify the deployment's linked
  SQLite version against SQLite's documented WAL-reset fixes before relying on WAL.
- CA4-38/70: hard queue budget, ordinary superseded-state/event loss order, nonblocking
  admission and one exceptional global `queue_overflow` gap when protected items alone
  cannot fit. Global invalidation does not alter the live current index or short-term buffer.
- Recovery approved on 2026-10-13: fresh valid producer assertions re-seed durable state
  baselines over successive bounded cycle batches. Admission is not acknowledgement.
  The global gap can close at an acknowledged fresh intake/full-cycle accounting boundary
  before all keys recover. Reads requiring unseeded keys stay unknown and incomplete;
  global closure never revives an old invalidated record. Failed/discarded seeds retry on
  a later fresh assertion; further irreducible losses advance baseline invalidation.
- A new HA intake is a current read of HA state, not a forced new device measurement.
  Layer 2's existing `unknown`/`unavailable`/`max_source_age` rules remain authoritative.
  An unavailable producer assertion can establish a durable baseline while that stream
  remains unavailable. Missing durable proof alone does not make the live device unavailable.
- No generic old-state fallback was selected. Desired-target Recovery checkpoints retain
  their existing separate contract. Managed-episode facts require owner proof; a fresh HA
  active reading cannot reconstruct an invalidated opening. Recovery-only unchanged seeds
  do not create live-buffer transitions, physical edges, holds or §4.8 observer deliveries.
- Testing approved: real behavioral verification using Decision Tables, Boundary Value
  Analysis, MC/DC, Property-Based Testing and Mutation Testing. The initial pytest,
  Hypothesis, mutmut, Ruff and mypy toolchain is installed/verified; numerical thresholds
  remain open. `CODE_RULES.md` contains the approved permanent code principles; no V2
  compatibility/migration requirement is implied.
- Git and deployment sections of `DEVELOPMENT_POLICY.md` remain proposals pending review.
  The bootstrap commit does not approve them. No commit, merge, push or deploy is implied.

## Work completed and evidence

- Clean-start preparation: removed 428 tracked V2 files (including the
  replaced parent initializer), added seven inert package initializers and the V3 test
  directory guide; replaced root README and marked inherited CLAUDE instructions historical.
  Kept V3 tooling, instruction files and historical documentation. No CI/deploy replacement
  or manifest was invented. Clean-start preparation was committed as `1eaba51` at the user's request. Verification: seven real qualified imports resolve inside this worktree without HA/V2
  modules in `sys.modules`; Ruff lint and format pass; mypy passes on all seven files;
  `git diff --check` passes. No application tests ran. The five behavioral techniques
  have no applicable rule, boundary, compound decision, property or executable function
  to mutate in these docstring-only packages; apply them to the first behavioral slice.

- Workspace/bootstrap, permanent code rules, testing-policy correction and approved module,
  SQLite and transaction decisions are recorded here and in the instruction/decision files.
- Researched bounded queues in Telegraf, OpenTelemetry, Vector and Prometheus and recovery
  patterns in Kubernetes/etcd. Rationale is in `QUEUE_OVERFLOW_DECISION.md`; authoritative
  behavior is owned by planning Layer 0 §§4.0/4.2/4.4/4.6 and the CA4-70 review.
- Updated planning Layer 0, Layer 3 historical consumers, Layer 5 managed-episode validity,
  CA4-70 review, registry/dependencies, backlog, overview and recap. Added scenarios for a
  seed volume above budget, unavailable sources, unchanged seeds, ordered updates,
  repeated overflow, closure with pending keys and crashes before/during/after closure.
- Reviewed §4.8 and Layer 6: notifications observe live committed state, independently of
  durable storage. Their semantics require no modification for this correction.
- `python3 scripts/check_v3_specs.py --issue CA4-70`, `--open` and `git diff --check`
  pass in planning. No V3 runtime, behavioral, crash, performance, CI or live test ran;
  this task changes specifications and instructions only.
- Committed only our eight CA4-70 planning files as `f84d4e7` with DCO sign-off. The
  implementation instruction/audit files are included in the requested separate commit.
  Existing Git/deploy proposals stay unapproved. CA4-69 belongs to the parallel
  specification work and was not edited. Use contextual patches against the latest worktree, avoid whole-file
  overwrites from stale copies, and recheck concurrent changes before writing.

- Environment verification: hash-checked wheel installation and `pip check` passed;
  Python/executable architecture is arm64, version 3.14.5. A temporary probe passed
  9 pytest cases including generated properties and asyncio; Ruff/mypy passed and
  mutmut killed 3/3 mutants. This is tool evidence, not Heima behavior validation.
  Commands, versions and limitations are in `TEST_ENVIRONMENT.md`.

## Earlier EvidenceInstant-first proposal — superseded by the payload slice

The clean-start commit is complete (`1eaba51`). The user requested discussion of the complete fact data model before agreeing on the first behavioral contract.
Proposed first slice: `L1-EVIDENCE-INSTANT`, Layer 1 §4 and its §10 acceptance case,
registry dependencies empty, checked at planning `761294d`. No application code yet.
Proposed files: `custom_components/heima/v3/contracts/instants.py`,
`tests/v3/contracts/test_instants.py`, `docs/v3/testing/EVIDENCE_INSTANT.md`.
Proposed API: semantic string type `EvidenceInstant`, strict validation/parsing of
`YYYY-MM-DDTHH:MM:SS.ffffff+00:00`, and explicit formatting from an aware datetime
(normalize its represented instant to UTC; reject a naive datetime). Contract-field
validation accepts only the exact canonical string and never silently repairs input.
Test evidence: validity decision table, date/fraction/offset boundaries, independent
validation-condition pairs where compound decisions exist, generated round trips and
normalization invariants, mutation scope on this module. Exact API names/error types
remain a proposal. This does not implement the cycle clock, scheduler or persistence.

## Complete fact data model — discussion, no new implementation approval

At planning `c8a68a8`, reread Layer 1 §§3/4/5 and Layer 0 §§4.0/5.
Specified envelope: immutable `HouseFact(fact_type, value, where, when, how)`, with
`Location`, canonical `EvidenceInstant`, and `Provenance(confidence, source, available,
evidence)`; structured `FactSource` vocabulary belongs to Layer 0. Value/evidence
allow depth 2 and at most 8 KiB canonical UTF-8 each; value additionally admits
qualifying frozen dataclasses. Deep freezing and RFC-8785 serialization are required.
Invalid value fails construction; invalid evidence becomes empty with a diagnostic,
without discarding the fact. Unavailable implies confidence None and unusable value.
State identity is WHAT+WHERE; change fingerprint includes availability, confidence,
normalized value and stable source, excluding when/correlation/evidence. Events have
no current-state identity; append ordering and state/event registration are runtime
metadata, not extra HouseFact fields. State when records the accepted change, not
last observation; observation coverage/source-report age remain separate mechanisms.
Proposed modules: instants, locations, sources, payloads, provenance, facts; pure
canonical serializer/freeze must exist before full fact construction. Concrete JSON
library and diagnostic delivery API (prefer pure construction results plus runtime
delivery over logging/I/O in value objects) remain to discuss. No code implemented.

## Claude Layer 0/1 sync — verified at planning `c8a68a8`

Read the supplied handoff and current owning sections; planning is clean and was not
edited. This is specification alignment, not approval to implement the proposed APIs.
The five HouseFact fields, identity, write-on-change, payload limits, deep immutability
and existing queue/recovery contract remain unchanged. Map the supplied eight items:

1. CA4-72, Layer 1 §3.1: `OperationalEventValue` has exactly notification_key, severity,
   context_version (integer >=1), context. No title/message; context holds closed fields
   and stable identifiers, never names/text/HA entity ids/person identities. Adapter
   checks the version registered for fact_type and its closed context schema; Layer 6
   renders delivery text. This restriction is for notification context, not a global
   ban on every FactSource.source_id. Typed value remains inside HouseFact.value.
2. CA4-74, Layer 5 §6.0: add reaction_descriptor_id to follow-up intent/occurrence and
   action notice occurrence. Intent projection retains it; notification context includes
   it. Keep subject as HouseFact.where, occurred_at as when; flatten follow-up facet
   maps into canonical JSON-text scalar expected.<facet>/observed.<facet> context keys.
   Read serialization examples: intent bytes 763/694/747; event bytes 891/786/856,
   all depth 2. These are documented fixtures, not freshly executed serialization tests.
3. CA4-79, Layer 0 §4 / Layer 1 §3.1 / Layer 5 §5.2 Decision record: reserve event
   claim reaction.decision owned by layer5.reaction_decision. ReactionDecisionValue is
   distinct from OperationalEventValue: ids, mode, outcome, reason tuples, flat tuple
   of failed capability_id strings, admission and admission suppression codes. Append
   once per evaluation identity when outcome != not_triggered; default retention.
   Existing notification claims remain; Layer 5 §6.0 typed occurrences have closing
   phases/response_request_id and consent reissued. Do not flatten typed occurrences
   into arbitrary generic messages or treat every event as a notification.
4. CA4-71, Layer 0 §4.5: no extra NotificationDeliveryRecord field. Permit ready->retired
   without delivery while preserving its audit fact; one digest attempt may acknowledge
   multiple ready records, each with its own delivered transition. Atomic audit+ready
   and operation uniqueness remain. Delivery transition policy belongs to Layer 6.
5. CA4-73 U3, Layer 0 §4.7: Layer-6 generation includes recipients/family options. Changes
   solely to them have no dependents, empty impact and no impact confirmation. These
   are configuration records, not new HouseFact/Provenance fields.
6. CA4-75/80, Layer 0 §4.8: add CommittedStateSubscription(subscriber_id, fact_key) and
   CommittedStateChange(fact_key, fact|None, cycle_when) to future runtime contracts.
   Core-only exact state keys; bootstrap declaration or atomic generation-swap
   redeclaration; initial delivery for added keys, stop removed keys. Post-in-memory
   commit async delivery, coalescing in cycle order, per-run initial value and isolated
   failures. No durable record, event fact, DAG dependency or durable-ack wait.
7. CA4-78, Layer 0 §4.7: retain every committed manifest and referenced layer generation
   indefinitely, read by id on slow path. Outside fact retention, no pruning job; only
   latest manifest active. This constrains future storage, not HouseFact shape.
8. CA4-70: global overflow invalidation and progressive recovery unchanged.

No contradiction found between these changes and the generic model reviewed so far.
The previous six-module proposal covered the generic fact primitives, not a complete
inventory of event, configuration and runtime-observer contracts. Need to account for
OperationalEventValue and versioned adapter schemas in that roadmap, with module
placement still a proposal. Keep Layer-5 typed values owned by Layer 5.
Updated WORKING_CONTEXT and RESUME_PROMPT only; no app code, runtime tests, spec edits
or additional commit. `git diff --check` passed for the handoff patch. Continue discussing
the complete model/API before approving the first implementation slice.

## Fact construction API — approved by the user

The user resumed fact definition; no request to implement yet. Layer 1 §3 rechecked
at clean planning `3525c1b`. User approved immutable dataclasses and one public fact-building
entry point taking explicit fact_type/value/location/instant plus source/confidence/
availability/evidence, assembling Provenance and HouseFact internally. Return a typed
construction result containing the valid HouseFact and bounded diagnostic descriptors
(not raw offending payloads). Essential invalid fields/value reject construction;
invalid optional evidence becomes empty and produces a diagnostic descriptor. Runtime
admission must consume/emit those diagnostics; no logging, HA event, I/O or implicit
clock in the pure builder. Result is local construction metadata, never an extra
HouseFact field or persisted envelope. Constructor/internal API details and precise
error types remain open; enforce validation across all supported construction paths.
Source authority and concrete value semantics remain owning-boundary checks, distinct
from universal shape checks. The construction approach and FactBuildResult are approved; implementing code, exact types/module details and first slice still require the ongoing discussion.

## Frozen payload / canonical serialization — proposal, unresolved library limit

User requested discussion; no implementation yet. Layer 1 §3 rechecked at planning
`299c9ff` (clean). Proposed stdlib representation: mapping proxies over new private
dicts, tuples for input lists, and preservation of qualifying frozen dataclass types
with frozen fields. Input tuple restrictions remain as specified; internal tuple
representation does not widen admissible input. No sorting of generic list contents;
Location room_ids has its own code-point set order, distinct from JCS key UTF-16 order.
Proposed single internal canonical-JSON wrapper for fact validation/size/equality/hash
and later fingerprints. Python hash is local, not a durable identifier; SHA-256 of
canonical bytes for contracts explicitly requiring stable digests. No new type tag
or rendered notification text added to the wire shape.
Candidate library `rfc8785` (Trail of Bits), pure Python/no dependencies, UTF-8 bytes
output; not installed or approved. Read README and source, compared to RFC 8785 §3.1
and Appendix B Note 1. Its int range ±(2**53-1) is intentionally stricter than exact
binary64 representability: it rejects 2**53 although that value is exactly representable.
Layer 1 §§3/4 admit int with JCS serialization and give no explicit such safe-int cap.
Report this contract/library mismatch before selection; do not silently reject extra
values, round big integers or convert them to strings. Need developer/spec-owner
clarification of intended integer domain or selection of a compatible serializer.
References: github.com/trailofbits/rfc8785.py/blob/main/README.md and
raw.githubusercontent.com/trailofbits/rfc8785.py/main/src/rfc8785/_impl.py,
www.rfc-editor.org/rfc/rfc8785.html, Python 3.14 types.MappingProxyType docs.
Only context updated; no planning edits, runtime tests or dependency changes.

## RFC 8785 versus other codecs — evaluation requested, no change approved

User requested evaluation of JCS alternatives including Protobuf. Primary references
reviewed: protobuf.dev/programming-guides/serialization-not-canonical/, proto3 guide,
Python generated-code guide and google.protobuf well-known types; RFC 8785 and RFC
8949 §4.2 deterministic CBOR. Protobuf deterministic encoding is not canonical across
schema/runtime changes; stable V3 fingerprints would still require a separate explicit
semantic projection/canonical rule. Typed proto int64/uint64 retain those integer
domains, but generic google.protobuf.Value stores numbers as double, so Struct/Value
is not itself a solution to exact large integer handling. Generated Python messages
are mutable, requiring boundary conversion to the approved immutable domain objects.
CBOR with a fixed deterministic profile is the plausible binary alternative for
generic maps/lists and exact integers; profile must specify numeric equivalence,
allowed types/tags and ordering. No performance/size measurements conducted.
Recommendation for current local Python/SQLite architecture: keep JCS as common
canonical rule, clarify numeric domain and pick a conforming implementation; no
demonstrated benefit yet from proto schema/codegen plus separate fingerprint codec.
Protobuf may be appropriate later for a concrete external typed protocol; independent
wire storage codec need not replace canonical semantics. A global canonical-rule
change would affect payload byte limits, fingerprints/config generations/operation
ids, scalar facet codecs, LocationKey projections and examples across layers.
No planning edit, library installation, code or benchmark; alternative evaluation is
not an approval to change the RFC-8785 contract.

## Codec direction and Layer-8 consumers — approved / verified

User accepted retaining RFC 8785 and explicitly requested CBOR remain a possible
alternative if measured performance problems justify it. This is an option to
evaluate, not an automatic format switch or approval to implement CBOR now. Keep
canonical encoding behind the common function; future binary persistence/transport
may be evaluated separately from canonical fingerprint semantics. The numeric domain is approved and aligned via CA4-96; concrete library selection
remains pending.

Checked clean planning `f52f86f`: Layer 0 diff since the prior Layer-8 work adds only
read-only handoff of the same RecoveryConfirmationOccurrence (§7.4.1) to Layer 8
pending-items projection, and health snapshots / degradation-diagnostic changes
(§9/§10) to Layer 8 health projection. Layer 8 §10.3 owns in-memory projections,
rebuilt from owners' current state at startup. Fact-mirroring entities retain the
existing §4.8 observers; recovery/health handoffs are owner-produced typed changes,
not new HouseFact events or additional persisted copies. Delivery is outside cycle
evaluation; no change to recovery/queue/persistence mechanisms or fact model.
Track these additional consumers when designing runtime delivery and bootstrap.
No contradiction found in those added handoffs. No planning edits, code, dependency
installation or runtime tests; context/resume updates only, diff hygiene checked.

## Numeric payload domain — approved; incorporated by CA4-96 on 2026-10-14

The user explicitly approved the numeric domain; Claude incorporated it in planning
`15ccdcd` (CA4-96), verified clean on 2026-10-14. Layer 1 §3 is now normative.
Layer 1 §§3/4 admit int and finite float with bool distinct; no explicit safe-int
range is stated. Approved domain for canonical payloads (value, evidence,
normalized frozen-dataclass fields and PersistedProjection): non-boolean int in
[-(2**53-1), 2**53-1]; finite binary64 float, including subnormals, with no generic
physical-range limit; bool only in boolean fields; no Decimal/Fraction/complex or
implicit string/int/float conversions. Quantitative field contracts retain their
stricter ranges/units and count/integer semantics. Integer-valued float is still
binary64 approximate measurement, not an exact arbitrary-size counter workaround.
JCS makes 1/1.0 and +0/-0 canonically equal; stricter contracts such as Layer 3
may reject negative zero. No generic decimal rounding; precise decimal or large
integer encodings need a separately declared schema, never silent string conversion.
Numeric violations follow value hard-fail versus evidence empty+diagnostic rules.
The approved safe-int cap is an explicit Heima restriction, not a rule required by
JCS. Layer-1 specification alignment is complete via CA4-96. See
NUMERIC_DOMAIN_HANDOFF.md for the approved decision and verification status. Candidate rfc8785 is compatible
with this proposed integer range, but no library installation or approval inferred.
Read RFC 8785 §3.1/Appendix B and candidate source; no runtime test or spec edit.

## Claude addendum — data-model mapping at `20bc9ae`

Read owning sections and CA4-84 review; planning worktree clean and read-only.
1. CA4-83, Layer 2 §2.6: add registry-owned Room(room_id, ha_area_id|None,
   display_name|None, floor:int, enclosure:interior|exterior=interior). Semantic
   fingerprint exactly (room_id,floor,enclosure); area/name are metadata. Store
   floor/enclosure, do not read live HA floor as semantics. Nonempty/unique room ids;
   unique linked areas resolved at staging; no-area room needs nonempty explicit name;
   linked area's current name is rendering fallback. Location still holds opaque ids,
   not Room objects; Zone/Topology resolve references through this Layer-2 owner.
2. CA4-84, Layer 1 §7: Opening gains optional display_name, excluded from Topology
   fingerprint. ResolvedConnection has exactly room_a,room_b,opening_id, no access_type
   or legacy connection_id; connections derive from door/door_window, never authored
   separately. Serialized access_type is an unknown-field rejection (CA4-84 review).
   Derived floor/enclosure/exposure views recomputed and checked against Room/Openings.
3. CA4-85, Layer 5 §4.2 Reaction catalog: Layer-5 generation is a reaction_id catalog
   pointing to current configuration generations with display_name metadata. A rename
   produces a new layer generation and composed commit, retaining the SAME Reaction
   configuration generation, authority, activations, consent and jobs; empty impact.
   Effective names unique after trim+NFC+case-fold comparison; composed collisions need
   explicit display_name. This normalization is for display-name collision checks,
   never Location/Room/fact_type/source stable ids. Zone definition fingerprint still
   includes its display_name per Layer 1 §6; execution-semantic fingerprint excludes
   it. Do not globally drop presentation metadata from configuration/audit records.
4. CA4-82, Layer 0 §§7.4.1/9/10: read-only recovery occurrences and health/diagnostic
   changes to Layer 8 remain as previously verified; no new persisted record/wait.
5. CA4-80, Layer 0 §4.8 / Layer 8 §10.3: generation-derived exact-key subscriptions
   re-declared atomically on swaps; supports per-room entity publishing. Not fact fields.
6. CA4-79, Layer 5 §5.2 Decision record: failed_guard_capabilities is flat capability_id
   tuple, not binding ids; one binding per capability per profile generation.

No contradiction found with the generic five-field fact draft in this scoped review.
New Room/catalog shapes belong to their owning registries; do not add them or display
names to HouseFact/Location. Layer 8 now authoritative (`5f4cf1b`), registry verified.
At the addendum checkpoint, first-slice and numeric-domain safe-int proposal were
unapproved. The user subsequently approved the numeric domain; the first slice
remains to agree. No planning edits, app code or runtime
tests; updated own context/resume only, patch hygiene checked.

## Layer 0/1 synchronization — 2026-10-14, `793b6a2`

Compared full Layer-0/1 diff from `20bc9ae`, reread changed sections plus owning
Layer-2/5 dependencies and reviews CA4-89/91/92/95. Planning clean, read-only.
- CA4-89 supersedes CA4-79: reaction.decision.<digest> is STATE, reserved pattern
  reaction.decision.*, owner layer5.reaction_decision. Digest is SHA-256 canonical
  [reaction_id]. One exact key per catalog Reaction at subject; ordinary write-on-change.
  ReactionDecisionValue removes snapshot_id and includes not_triggered/normal_exit
  via the single ReactionEvaluationOutcome. No per-cycle identity inside its value;
  failed_guard_capabilities remains flat capability_id tuple. Latest retained, default
  14-day retention for superseded records. Removal/invalidation emits available=False;
  next evaluation of a valid successor recovers current state (Layer 5 §5.2/CA4-95).
- Historical CA4-86 response taxonomy was superseded by CA4-118: current Layer 0
  §5 records a verified `UserActor` with independent household role and HA
  administrator axes, and a response uses the `user_response` kind. Attributable
  actor references stay in governance, not operational provenance.
- CA4-87, Layer 0 §4.7: accepting learned Reaction proposal creates configuration via
  composed commit with empty impact. Atomic transaction includes its review transition,
  manifest, layer records and invalidations; catalog edits explicitly in this path.
- Layer 0 §4.2/Layer 1 §3.1: advisory_feedback dedup by
  (advisory_operation_id, action), scoped to its event family, not generic equality.
- CA4-91, Layer 2 §2.7 / Layer 1 §6: common display-name rule, explicit names nonempty
  trimmed and <=64 Unicode characters after NFC. Uniqueness per kind: Room/Zone/Reaction
  global, Sensor/Actuator per Location, Opening per owning room. Compare trim+NFC+
  case-fold; composed names across all shipped locales. Live HA fallback names exempt
  from uniqueness check. Sensor gains display_name. Names remain outside semantic
  fingerprints; Zone full definition fingerprint still includes name. Never normalize ids.
- CA4-92 + CA4-104, Layer 1 §7 (planning aa4455a): OpeningType is now
  door/window/door_window/passage; eight CompassOrientation values. Orientation is
  forbidden for passage; for other types it remains optional unless a consumer
  requires it. Opening.entity_id is removed/rejected in serialized input. Opening
  state comes via Sensor.related_opening_id or Actuator.opening_id, whose staging
  must reject passage. Connections derive exactly from door/door_window/passage;
  no access_type or connection_type. See final CA4-104 checkpoint for floor rules.

Generic HouseFact fields/identity/deep freeze/JCS/depth/8-KiB/value-vs-evidence error
policy unchanged. No contradiction found in reviewed changes; confirmed one outstanding
approved-decision/spec alignment: safe-int numeric cap still absent from Layer 1 §3.
NUMERIC_DOMAIN_HANDOFF.md remains pending for Claude; do not silently treat it as
incorporated or edit planning. Numeric/library-dependent implementation waits alignment.
Ran planning checker --open: 8 layers/127 contracts/95 issues/0 open/71 reviews,
structural only. No application code/tests or spec edits. Updated implementation
handoff/instructions, diff hygiene checked; no commit requested/made.

## CA4-96 verification — 2026-10-14, `15ccdcd`

Planning clean and read-only. Compared the complete numeric-domain commit against
NUMERIC_DOMAIN_HANDOFF.md and reread Layer 1 §§3/4/4.3/10, Layer 0 §4.1, Layer 5
§6.0 facet codec and CA4-96 review/registry closure. All agreed numeric rules are
incorporated: inclusive safe-int domain, finite binary64/subnormals, bool distinct,
no implicit conversions or Decimal/Fraction/complex, generic canonical equalities,
stricter owning contracts preserved, value hard failure versus evidence soft failure.
PersistedProjection and facet codec reference the same owner; Layer-2 configuration
keeps its own contracts. No discrepancy found in this scoped comparison.
Ran check_v3_specs.py --issue CA4-96 and --open: 8 layers, 128 contracts, 96 issues,
0 open, 72 reviews. git diff --check passed. Structural/scenario review only, no
behavioral implementation/test or benchmark. Updated own handoff/context/resume and
policy status; no planning edit or commit. This supersedes earlier numeric-pending
checkpoints. rfc8785 library/version and frozen payload implementation remain to agree.

## Concrete codec / freeze — approved on 2026-10-14

User asked to proceed to library/frozen payload selection. No application implementation
started. Planning is now clean `9cd077e` (CA4-97): Layer 2 §2.4 explicitly applies the
Layer-1 domain to formula-result payloads, preserving configuration-specific limits.
CA4-97 leaves the agreed numeric domain unchanged.

Propose rfc8785==0.1.4, isolated behind canonical_json_bytes; private copied dicts
with MappingProxyType, list-to-tuple deep freezing, qualifying dataclass type retained
with frozen fields, explicit JSON projection for the serializer. Never pass raw HA
objects or arbitrary mappings/tuples directly into the third-party codec and treat
its wider acceptance as the input contract. Fact equality/hash must use canonical
content, not auto-generated Python collection comparisons/hash. Stable digests remain
separate from local Python hash. No codec framework or CBOR implementation now.

Fetched official PyPI 0.1.4 metadata and universal pure-Python wheel to /private/tmp.
Requires Python >=3.8, no runtime dependencies. SHA256 verified:
520d690b448ecf0703691c76e1a34a24ddcd4fc5bc41d589cb7c58ec651bcd48.
Loaded wheel via sys.path using project native Python 3.14.5 -B, without installing
it into .venv-v3 or changing requirements. 13 targeted checks passed: safe-integer
extremes/rejection of next integers, finite minimum subnormal, signed-zero canonical
form, 1.0 form, bool distinction, UTF-16 object-key order and tuple-array encoding,
NaN/infinities rejected. Separate check confirmed MappingProxyType unsupported by
raw library; explicit projection is needed. This is a library compatibility probe,
not full conformance/Heima behavioral testing or a performance benchmark.

Proposed first slice is now the shared payload validation/freezing/canonical codec
(Layer 1 §3, L1-NUMERIC-DOMAIN / L1-DEEP-IMMUTABILITY, plus §4 projection shapes),
before full HouseFact assembly. This revises the earlier EvidenceInstant-first
proposal; user has now approved this implementation scope and rfc8785 0.1.4, requested the
preceding instruction changes be committed, then this first slice implemented.
Candidate files canonical_json.py/payloads.py and focused tests/evidence; exact API
remains to agree. Apply all five behavioral testing methods to changed own code,
and standard JCS vectors to verify the dependency boundary.
Only WORKING_CONTEXT updated; existing pending handoff edits preserved. No code,
installation, spec edit or commit. Patch hygiene checked.

## First behavioral slice completed — 2026-10-14

- The user approved rfc8785 0.1.4, private mapping/tuple deep freezing and the
  shared payload/codec slice. Prior instruction/handoff changes committed first
  as `7ca1700`, as requested. Current slice changes remain uncommitted. Final checks reran successfully in the
  actual implementation worktree (not only the temporary development copy), including
  109 cases, lint/format/types/pip consistency and six supplementary mutants.
- Added canonical_json.py and payloads.py: shared JCS projection, bounded value
  validation/freezing, mapping-only projections, evidence soft failure with typed
  diagnostics, canonical-content equality/hash. No raw HA object retention.
- Added separate hashed runtime lock, focused tests, mutmut-only pyproject.toml,
  six targeted module/decorator mutations and permanent five-method evidence.
  Kept tool lock/versions unchanged. Updated README/test-environment/readiness/resume.
- Tests: 109 passed with seed 3145; all 134 statements and 52 branches reported
  covered. Explicit decision table/BVA/MC/DC/property evidence in
  testing/PAYLOAD_CONTRACT.md. Ruff lint/format and mypy pass. Runtime hashed wheel
  installed in .venv-v3; pip check/patch hygiene verified.
- Mutation source scope: both modules; 265 generated, 231 killed, 34 survived and
  reviewed as equivalent for the runtime contract, no timeout/error/untested.
  Complete survivor diffs/rationales in testing/PAYLOAD_MUTANT_REVIEW.md. Additional
  six module/decorator mutants killed by named tests. Fresh run after adding missing
  validator/hash/context cases avoided cached mutation results. No raw 100% score claimed.
- No full HouseFact construction or actual diagnostic emission exists yet; returned
  diagnostic descriptors will be consumed by the future builder/runtime. No JSON
  text decoder: duplicate-key rejection belongs at the future decoding boundary.
  No performance/HA/live/storage/crash verification or deployment.
- Planning checked at `9cd077e` (clean): CA4-97 aligns formula payloads with the same
  numeric domain; no changed Layer-1 behavior or spec edits in this implementation.

## Layer-0 temporal foundation — 2026-10-14

The user authorized continuing Layer-0 implementation. Scoped this next block to
fully specified immutable timing definitions (Layer 0 §§3.1/3.2/3.4/3.4.1), with
Layer 1 §4 EvidenceInstant as a required dependency; planning `9cd077e` is clean.
Implemented instants.py (strict parsing/validation, explicit producer normalization)
and timing.py (Window, AtJob, WeeklyRecurrence, IntervalRecurrence, CronEntry,
CalendarWindow). Weekly matches uses an explicit ZoneInfo and classifies both
physical DST-fold occurrences; CalendarWindow uses half-open containment.
No ambient wall clock is read by these modules; objects store canonical strings.
Shared duration normalization excludes bool/zero/negative/nonfinite/overflow, and
civil fields validate their exact bounds. Window remains a comparison value.

Tests: 92 new cases, 201 total with existing payload tests, seed 3145. New modules
report 109 statements/36 branches covered. Five-method evidence and limitations in
testing/TIMING_CONTRACT.md; mutmut: 188 total, 110 killed, 78 runtime-contract
equivalent survivors reviewed in testing/TIMING_MUTANT_REVIEW.md; no errors/timeouts.
Seven supplementary module/decorator mutants killed. Regression demonstrated before
fix: Python 3.14 accepts 24:00:00 and normalizes it; added parse round-trip identity
check rejects it. Mutation found implicit host-time-zone use was not distinguished;
added explicit UTC/Tokyo tests, reran fresh mutation stats. Ruff/mypy pass.

This is the temporal contract foundation, not all Layer 0. Monotonic dispatch,
replacement/cancellation, weekly next-due DST execution policy, cycle clock/epochs,
calendar I/O/cache, LearnedWindow (needs Location), WarmupGate consumers, provenance,
persistence/queue/outbox/holds/recovery/health/observers remain unimplemented. No
HA integration, spec edits, new dependency, commit or deployment. Earlier pending
payload implementation changes are preserved, not silently committed.

## Critical code review — 2026-10-14

Reviewed all four implemented contract modules and behavioral tests against planning
9cd077e (clean), chiefly Layer 0 §§3.1/3.2/3.4 and Layer 1 §§3/4. Confirmed and fixed
one missing check: IntervalRecurrence accepted a Window subtype that bypassed
post-init even with invalid seconds. Normal Window construction was already safe;
this was missing independent interval admission required by §3.1. Retained interval
is now constructed via Window/the shared validator; valid seconds normalize to float
and the source object is unchanged. No spec or product-policy change.

Regression demonstrated first: 12 failures/3 passes, including Hypothesis shrinking
to 0.0. Added 15 cases/properties: complete suite 216 passes, seed 3145; timing/instant
coverage 110 statements/36 branches; Ruff/type/format pass. Five-method evidence in
testing/TIMING_CONTRACT.md. Three new targeted behavioral mutations killed; all seven
previous timing supplements still killed (10 total). Earlier full mutmut counts are
historical; no fresh full mutmut run claimed. No other confirmed defect in this
review. Performance, full builder/runtime diagnostics, scheduler, persistence/crash
and HA/live integration remain unverified/unimplemented as previously recorded.

All preceding local implementation changes preserved; review edits also uncommitted.

## AtJob dispatcher — 2026-10-14

User requested commit then continuation. Created signed commit e3e4314 for payload,
temporal contracts, reviewed nested-duration fix, test evidence and handoff. Worktree
was clean after commit. Planning remains 9cd077e (clean), read-only.

Implemented runtime/timing.py: explicit monotonic timer port, register/cancel keyed
by (owner, job_id), once-only handoff, stale-arm suppression, selective wall_clock
re-arm against unchanged due, cancellation of all pending arms. Admission revalidates
AtJob; failed validation or timer scheduling preserves existing registrations.
Timer calls/dispatch must be serialized and callbacks deferred. This small port/API
is an implementation choice respecting §§3.1/3.5, with no new dependency or policy.
Layer 5 retains generation/activation/arm-revision checks after handoff.

Tests: 25 new, 241 total passing, seed 3145; 59 scheduler statements/18 branches
covered. Ruff/type/format/patch checks pass. Five-method evidence in
 testing/ATJOB_DISPATCH.md; no compound Boolean gates in new module, so MC/DC has no
new compound decision. Fresh mutmut: 95 total, 87 killed, 8 survivors (only generic
TypeError prose), all exact diffs reviewed in testing/ATJOB_MUTANT_REVIEW.md.
Updated default mutation scope to include this module and tests/v3.

New dispatcher/tests/docs/config changes remain uncommitted. No concrete timer/HA
adapter, diagnostic emission, clock discontinuity detection/gaps, recurrence next-due,
DST execution, persistence or live verification was implemented. This internal API
raises admission errors for the future runtime boundary to diagnose; it does not
claim completion of all §3.1 service requirements. No specs/push/deploy changed.

## Hardware portability steering — 2026-10-14

The user requires AtJob correctness on Raspberry Pi through desktop hardware.
Reviewed dispatcher under this constraint and official HA/Python documentation.
Added four tests/properties for delayed dispatch, overdue invalidation/replacement,
and a reversed-order burst of 1000 equal-deadline jobs. Complete suite 245 passes
(seed 3145); lint/format pass. This is simulated semantic verification, not hardware
performance evidence. Production source unchanged, prior mutation scope still valid;
no additional mutation/benchmark claim. Test/docs changes remain uncommitted alongside
the preceding dispatcher block; e3e4314 remains last implementation commit.

Found a concrete adapter requirement: asyncio call_later/call_at may wake one clock
resolution early. The unimplemented concrete adapter must preserve minimum elapsed
deadlines with a monotonic due check and account for clock resolution without busy
waiting. Representational microseconds do not imply timer precision or latency.
Brief owner handoff/no blocking work follows existing code rules. Do not silently
add hardware-specific rounding, grace periods, lateness discard or queue limits.
See testing/ATJOB_DISPATCH.md for sources and remaining verification.

## Concrete monotonic adapter — 2026-10-14

At user's request, committed dispatcher + hardware-lateness tests as signed be83856;
worktree was clean. Planning remains 9cd077e (clean), read-only. Implemented
adapters/ha/monotonic_timer.py: inject existing asyncio loop, compute monotonic due
once, guard early callbacks, asynchronously re-arm beyond the clock-resolution
horizon, deliver once and release owner references on cancel/delivery. No polling,
worker/task per timer, wall-clock read or new dependency. Exact representable sums
remain unchanged; TwoSum/nextafter preserve minimum waits when float addition rounds
down, verified with an independent Fraction oracle. Standard loop clock metadata
is read once; alternative loops supply matching resolution explicitly.

Tests: 41 new, 286 total pass (seed 3145), including two actual Python asyncio-loop
cases and a scheduler/adapter early-wakeup replacement case. All 64 adapter statements/
18 branches covered; Ruff/type/format/patch checks pass. Five-method evidence in
 testing/MONOTONIC_ADAPTER.md. Fresh mutmut: 117 generated, 92 killed, 25 survivors
(24 generic-error prose, one erased cast annotation); exact diffs reviewed in
 testing/MONOTONIC_ADAPTER_MUTANT_REVIEW.md. Default scope includes all six modules.

Adapter/tests/docs/config changes remain uncommitted. This is actual stdlib asyncio
evidence on local native Python, not HA lifecycle integration or an ARM workload
benchmark. No latency/CPU/memory guarantee, lateness policy, capacity threshold or
supported hardware matrix was chosen. Diagnostic emission, cycle clock/gaps,
recurrence next-due/DST, HA bootstrap/unload wiring and storage remain pending.
No specs, push or deployment changed.

## Cycle clock/classification — 2026-10-14

User requested commit and next step. Signed beaac58 commits the guarded asyncio
adapter/tests; worktree was clean. Planning remains 9cd077e (clean), read-only.
Implemented runtime/clock.py with explicit canonical wall/int monotonic-nanosecond
inputs: strict cycle progression, shared cycle/periodic comparison baseline,
exact >1 s classification and bootstrap durable-floor/downtime separation. Invalid
readings/overflow preserve state. No ambient clock/I/O, dependency or tolerance added.
Outcomes describe re-arm requirement and floor comparison; they do not emit runtime
diagnostics or certify observation continuity.

Tests: 33 new, 319 total pass with seed 3145; 68 statements/18 branches covered.
Ruff/type/format/patch pass. Five-method evidence in testing/CYCLE_CLOCK.md; no new
compound Boolean decision, single-predicate gates tested. Fresh second mutmut run:
125 total, 112 killed, 13 contract-equivalent survivors reviewed in
 testing/CYCLE_CLOCK_MUTANT_REVIEW.md. First run found two missing result assertions;
added them and reran without cache. Three supplementary constant/decorator mutations
killed. Default mutation scope now includes all seven implemented modules.

Found an unresolved §3.5 backward-gap case: between checks 60 s apart, -2 s clock
correction advances wall by 58 s. Detector must classify backward, but no cycle
freezes and the specified gap-start condition never occurs. Prepared exact note in
clarifications/CLOCK_GAP_BOUNDARIES.md for user/Claude review. The user explicitly approved preparing the note for Claude;
it is ready to hand off. No message sent, issue opened
or spec edited. Gap bounds/diagnostic policy were deliberately not chosen in code.

New code/tests/evidence/config/handoff are uncommitted. Real paired-clock reads,
engine barrier/ingress time normalization, periodic service, diagnostic emission,
scheduler re-arm integration and durable gap/floor paths remain pending. Pure
classifier accepts the clarified independent facts, including slow-loop pause without
clock drift. No HA/ARM benchmark, push or deploy.

## CA4-98 synchronization and implementation — 2026-10-14

User supplied planning handoff dd89383. Verified actual clean HEAD, normative Layer
0 §§3.5/10/13, review and registry. The backward-gap clarification is resolved; updated
clarifications/CLOCK_GAP_BOUNDARIES.md with the definitive mapping, retaining original
counterexample as history. Planning was not edited.

Updated runtime/clock.py: floor position means previous cycle+1us (fixed equality
regression); comparison returns detection point, exact bootstrap offset, regression/
re-arm requirements and immutable ClockGap boundary intent. Adjacent-cycle bounds
cover non-frozen detection. Periodic output opens with end pending and updates the
shared baseline; finish(tick) computes a later end, waiting under the frozen-floor
rule. Caller retains and consumes independent intents. No merging, durable schema,
acknowledgement or emission mechanism invented; closed intent is not a durable gap.

336 tests pass with seed 3145 (17 new); lint/format/mypy/patch pass. Five-method
mapping in testing/CYCLE_CLOCK.md. Floor equality regression demonstrated failing
before fix. Fresh mutmut: 198 total, 185 killed, 13 reviewed equivalent survivors in
 testing/CYCLE_CLOCK_CA498_MUTANT_REVIEW.md. Strengthened periodic-floor metadata
assertions after first run exposed three behavioral survivors, reran fresh. Four
supplementary threshold/frozen-decorator mutants killed.

All clock implementation and synchronization changes remain uncommitted; latest
commit remains beaac58. Actual HA clock/periodic service, coordinator diagnostics,
immediate scheduler re-arm orchestration, durable gap acknowledgements and historical
read completeness remain unimplemented. No HA/ARM benchmark, push or deploy.

## Critical clock review — 2026-10-14

Reviewed clock boundary/classification code and its scheduler/asyncio consumers
against clean planning dd89383. Confirmed/fixed one code error: a forward correction
while still below the floor wrongly opened a frozen backward-style gap. next_cycle
now requires backward AND behind to use frozen bounds; forward bounds are always
adjacent detecting-cycle instants. Older backward gaps remain independently open.
Regression + property demonstrated two failures before fix. 338 total tests pass;
Ruff/type/format/patch pass. Five-method evidence appended to CYCLE_CLOCK.md.
Fresh mutmut: 202 generated, 189 killed, 13 same reviewed equivalent survivors;
four supplementary mutations still killed. No other confirmed implementation defect
found in this scoped review. All clock/review changes remain uncommitted.

Found a concrete unresolved spec contradiction: §3.1 requires due-current_cycle
for wall_clock arm/re-arm, but §3.5 keeps that instant ahead of corrected wall during
freeze. Reproducer with real helper APIs and fake timer: wall=100, due=110; at mono=1
wall=98, cycle=100.000001; cycle-based re-arm waits 9.999999 s vs 12 s to actual due.
Prepared exact Claude prompt in clarifications/CLOCK_SCHEDULING_REFERENCE.md. This
blocks the combined clock/scheduler reference choice; did not change either spec or
scheduler silently. CA4-98's resolved gap rule remains valid. No message sent to Claude.
No HA/ARM/live/persistence test or deployment was claimed.

## CA4-99 execution references applied — 2026-10-14

User supplied handoff d58431c. Verified clean planning HEAD and normative §§3.1/3.5/13,
review/registry. The execution-reference contradiction is resolved; updated
clarifications/CLOCK_SCHEDULING_REFERENCE.md, retaining original prompt as history.
No planning edits or new policy/dependency/tolerance.

Added immutable validated ExecutionClockReading(wall,cycle_instant) in runtime/clock.py.
CycleClock.read_execution applies the floor without consuming a cycle/comparison;
cycle and periodic outcomes expose the pair from their captured wall reading.
AtJobScheduler.register/rearm_wall_clock now require the pair, choosing wall for
wall_clock and cycle_instant for elapsed. Single-instant API intentionally rejected;
all repository consumers (tests only) migrated. No public HA or durable schema exists
for this internal API. Fresh/current reading belongs to the future runtime boundary.
Calendar exhaustion fails before consuming a sample when no successor is representable.

Regression demonstrated first on prior API: 9.999999s versus required 12s. After the
paired-API migration, cycle/periodic/bootstrap cases wait 12s, deliver at wall110 once,
keep due/id unchanged; elapsed hold remains 30s. A firing-cycle test keeps its floored
when distinct from due. 355 tests pass (17 new), seed3145; lint/format/mypy/patch pass.
Five-method evidence in testing/CA499_EXECUTION_REFERENCES.md. Fresh mutmut on both
changed modules: 330 generated, 301 killed, 29 equivalent survivors (28 prose, one
unread sentinel), exact diffs in CA499_MUTANT_REVIEW.md. Five supplement mutants killed.
Default broader mutation scope remains seven modules.

All clock/CA4-98/review/CA4-99 changes remain uncommitted; last commit beaac58.
No actual HA clock-reader/periodic service, automatic diagnostic/re-arm lifecycle
wiring, durable gap acknowledgement, recurring next-due/DST or ARM benchmark exists.
Pure component integration and prior stdlib loop tests are not HA/live evidence.

## Next action

Continue internal recurrence next-due/DST calculation in Layer 0 §3.1, using the
paired execution reference per pattern/basis. Read current contract/dependencies
before coding. Clock execution-reference and CA4-98 gap-boundary ambiguities are
resolved. Future coordinator/HA/persistence wiring must consume current snapshots,
respect re-arm requirements and keep durable acknowledgement separate from gap intent.
Git/deploy policy proposals remain pending review.


## Latest checkpoint — weekly calculator, 2026-10-14

Committed the previously verified clock/CA4-98/review/CA4-99 changes as signed
commit 551caa7 (feat: add V3 cycle clock and basis-specific execution references).
This supersedes the preceding uncommitted-state notes; clean before this slice.
Planning rechecked clean at d58431c, read-only, including §§3.1/3.2 and Layer 1 §4.

Added runtime/recurrence.py::plan_weekly_job: pure weekly next-future-due calculation
using injected ZoneInfo and raw wall, preserving AtJob identity and wall_clock basis.
First fold only; missing local minutes map to first valid instant, with bounded binary
search rather than scanning seconds. Tests cover Rome spring/fall, 167/169-hour weeks,
Lord Howe half-hour gap, Apia skipped day, configured-vs-host civil dates, exact due
boundaries, invalid shapes, calendar exhaustion, and generated matching/future/floor
independence properties. Host timezone varied and restored in weekly tests.

407 total tests pass, 52 weekly cases including PBT, seed3145. Ruff check/format,
mypy and diff checks pass. Five-method evidence in testing/WEEKLY_RECURRENCE.md;
fresh mutmut 129 generated: 91 killed, 5 nontermination timeouts, 33 reviewed
equivalent survivors, exact diffs in WEEKLY_MUTANT_REVIEW.md. Default scope now
eight modules. No new test threshold or development/Git/deploy policy.

Developer authorized preparing the Claude prompt for the interval precision gap:
clarifications/INTERVAL_PRECISION.md. Valid Window(0.0000001) is lost by microsecond
deadline arithmetic; 1.5 µs is also inexact. Normative rejection/rounding/minimum and
numeric interpretation remain unresolved. No interval-next-due implementation or
shared-validator change. Do not silently choose a policy. No message sent to Claude.

This weekly slice and its docs remain uncommitted. It is a calculator, not the full
CronEntry service: automatic recurring re-arm, served-occurrence replay protection,
timezone-change coordination, HA wiring, durable configuration/gaps remain future
work. No HA/live/ARM benchmark or deployment claimed.

### Exact next action

Obtain Claude's normative interval representability handoff before implementing
interval due generation. Then build the bounded CronEntry lifecycle using the existing
paired clock API and monotonic dispatcher; explicitly protect weekly occurrence
identity during clock/timezone changes. Re-read current planning contracts first.
Git/deploy proposals still await review.


## Latest checkpoint — CA4-100 applied, 2026-10-14

Verified clean read-only planning HEAD 34ce913, normative owning/dependent sections
and registry/review. It resolves INTERVAL_PRECISION.md; note updated while retaining
historical prompt. contracts/deadlines.py adds derive_instant(anchor,Window,
strictly_after=False): canonical decimal, exact integer ratio, inclusive/strict
microsecond selection and overflow preflight. Immutable Unrepresentable carries
inputs for diagnostics. Window unchanged. runtime/recurrence.py adds plan_interval_job
(cycle_instant/elapsed) and register_interval_job for one guarded admission;
overflow returns diagnostic input without changing timers. Caller must publish it.
Weekly calculation unchanged; no existing float-seconds timedelta producer to migrate.

445 V3 tests pass, 38 new, seed3145; lint/format/mypy/diff pass. Five-method evidence
in testing/CA4100_DEADLINES.md. Fresh mutation: 239 generated, 180 killed, 5 unchanged
weekly timeouts, 54 equivalents (21 new prose/ASCII aliases, 33 reviewed weekly),
exact diffs in CA4100_MUTANT_REVIEW.md. Supplement frozen diagnostic mutant killed.
Default scope nine modules. No new dependency/policy. Weekly and CA4-100 changes
remain uncommitted; last signed commit 551caa7.

Full CronEntry automatic lifecycle, served-occurrence protection, HA timezone wiring,
diagnostic publication, CalendarViewRequirement staging and persistence remain
unimplemented. Their acceptance gates have not run; no HA/live/ARM/deploy claim.
Future owner deadlines/horizons must use derive_instant; L2 strict and L5 whole-ms
rules remain valid.

### Exact next action

Proceed to bounded CronEntry lifecycle above existing single-arm planners and
AtJobScheduler: recurring re-arm, callback failure isolation and served-weekly
occurrence protection during clock/timezone changes. Re-read current Layer 0
§3.1/§3.5/§9/§13 first and surface any missing policy. Static calendar horizon
staging and diagnostic publication belong to future coordinators/adapters.
Git/deploy proposals remain pending review.


## Latest checkpoint — standing interval lifecycle, 2026-10-14

Committed all verified weekly and CA4-100 changes at user request: signed b2bff62,
feat: add V3 recurrence planning and exact deadline construction. Clean before this
slice. Earlier uncommitted notes are superseded. Planning rechecked clean 34ce913,
read-only; Layer 0 §3.1/§3.5/§9/§10/§13 apply.

Added runtime/interval_recurrences.py::IntervalRecurrences for standing interval
rules. It uses the existing planners and shared monotonic dispatcher, explicit fresh
clock capture and non-raising diagnostic sink. Callback failures are diagnosed and
finally re-arm the current rule; reentrant cancel/stop/replacement cannot resurrect
an older rule. Replacement admission failure preserves accepted state. Overflow
is reported before changing timers. Re-arm infrastructure failure/overflow retains
the standing definition with no pending timer and an explicit diagnostic; no retry
policy invented. Stop cancels only owned registrations; restart from supplied rules
arms fresh from now, without recovering countdowns.

469 tests pass, 24 new, seed3145; Ruff lint/format, mypy and diff pass. Five-method
matrix in testing/INTERVAL_LIFECYCLE.md. Fresh mutmut: 119 generated, 107 killed,
12 generic-prose equivalents, no timeout/error/skipped; exact diffs in
INTERVAL_LIFECYCLE_MUTANT_REVIEW.md. Three public diagnostic frozen-record mutants
killed by mutation_interval_recurrences.py with a passing baseline. Default scope
now ten modules. No new dependency, policy or timing threshold.

New lifecycle slice remains uncommitted; last signed commit b2bff62. Not yet a full
CronEntry service: weekly served-occurrence protection and timezone updates are
pending. Persistence of standing rules and automatic HA restart restoration,
HA diagnostic logging/publication, one-shot callback fault-boundary integration,
calendar staging and clock coordinator remain future work. No live HA/ARM/deploy
claim. Diagnostic sink must log/publish promptly without raising; this service does
not silently swallow infrastructure sink failures.

### Exact next action

Review the interval lifecycle before committing its slice, then implement weekly
lifecycle and served-occurrence identity/timezone re-arm against current Layer 0
§3.1/§3.5/§9/§13. Keep basis-specific references and CA4-100 deadline rule. Clarify
any missing occurrence policy through the existing Claude workflow rather than
choosing silently. Git/deploy proposals remain pending developer review.


## Latest checkpoint — shared callback boundary / weekly clarification, 2026-10-14

Committed verified interval lifecycle at user request as signed f92639a,
feat: add V3 standing interval recurrence lifecycle. Clean before this slice;
earlier uncommitted-state notes superseded. Planning checked clean/read-only at
34ce913, Layer 0 §3.1/§3.5/§9/§10/§13.

Found missing weekly occurrence identity rules for timezone changes and replacement.
Example: Monday 07:00 Rome served at 05:00 UTC; switch to UTC at 05:01 makes that
Monday 07:00 future again. Spec says no replay without defining identity/memory.
Requested civil date also differs from delivered date for skipped-day gaps; a backward
clock correction can revisit a served request. User authorized the Claude prompt:
clarifications/WEEKLY_OCCURRENCE_IDENTITY.md. No planning edit/message sent, no new
identity/reset/retention policy chosen. Full weekly lifecycle remains dependent.

Completed independent shared callback isolation: runtime/job_callbacks.py with
JobCallbackFault, invoke_job_callback and isolate_job_callback. Intervals reuse it
within existing finally re-arm; existing interval-module import remains valid.
One-shot wrapper integration proves a failed job is consumed once and other owners
continue. Diagnostic infrastructure errors and BaseException control signals propagate.
Actual coordinator must use the wrapper; low-level dispatcher behavior unchanged.
Updated supplementary lifecycle mutation runner for diagnostic-class relocation.

479 V3 tests pass, 10 new, seed3145; lint/format/mypy/diff pass. Five-method evidence
in testing/JOB_CALLBACK_BOUNDARY.md. Fresh mutmut on both changed modules: 144 generated,
124 killed, 20 generic-prose equivalents, no timeout/error/skipped; exact diffs in
JOB_CALLBACK_MUTANT_REVIEW.md. Three frozen public-record supplement mutants killed.
Default scope eleven modules. No new dependency/policy, live HA/ARM/deploy claim.
This new callback slice and clarification remain uncommitted; last signed commit f92639a.

### Exact next action

Obtain Claude's normative handoff defining weekly occurrence identity, consumption,
replacement scope, clock/timezone behavior and bounded transient memory before
implementing that dependent lifecycle. Keep existing first-fold/gap calculator,
CA4-98/99 basis rules and CA4-100 duration construction. Future HA diagnostic wiring,
calendar staging and durable configuration remain unimplemented. Git/deploy proposals
still await developer review.


## Latest checkpoint — CA4-101 applied, 2026-10-15

Verified clean read-only planning HEAD 0b82d61, normative L0 §3.1/restart/§13,
L5 §7.2/§7.2.1 and CA4-101 registry/review. Weekly CronEntry is OUT of Initial V3,
not a blocked feature. Clarification WEEKLY_OCCURRENCE_IDENTITY.md marked resolved.

contracts/timing.py now types/validates CronEntry.pattern as IntervalRecurrence only;
RecurrencePattern removed. Runtime interval gates reject reconstructed legacy weekly
entries. Existing interval lifecycle and shared callback isolation unchanged.
Removed internal plan_weekly_job (only test consumers); replaced with pure
next_weekly_occurrence(pattern,canonical_now,ZoneInfo) -> frozen WeeklyOccurrence
(requested_date: civil date, start: EvidenceInstant). No job metadata or paired-clock
parameter; consumers use the raw wall reference and build wall_clock AtJob boundaries.
Requested civil date survives missing-time resolution, including Apia's skipped day;
merged physical starts retain distinct requested dates for L5 to consume. No native
datetime instant crosses the output boundary; civil date is an in-process value.

486 V3 tests pass, seed3145; Ruff lint/format, mypy and diff pass. New rejection
regression failed on prior code as expected. Evidence in CA4101_OCCURRENCES.md.
Fresh mutmut timing+recurrence: 305 generated, 210 killed, 5 known search timeouts,
90 equivalents (80 generic prose, 1 cast, 9 search variants), exact diffs in
CA4101_MUTANT_REVIEW.md. Supplements: 10 timing mutants and 2 weekly occurrence
mutants killed, clean baselines. Default scope stays eleven modules, no dependency
or policy change. Newer two merged-date test instances added after mutation/source
freeze. No live HA/ARM/deploy claim.

CA4-101 and prior shared-callback changes remain uncommitted; last signed f92639a.
No L5 activation/session implementation exists: served-date RAM, equal-start merge,
late session remaining-time admission, timezone re-arm and restart activation rules
are now specified and must be implemented THERE. No generic weekly lifecycle next.

### Exact next action

Review/commit shared callback and CA4-101 slices when requested; continue Layer 0
integration with actual clock/coordinator/HA diagnostic ports and periodic interval
wiring, or the next agreed bounded foundation contract. Calendar staging, persistence
of standing configuration and durable gaps remain future work. Do not schedule a
weekly CronEntry or implement a Timing-level served-date ledger. L5 session fixtures
belong to the future presence-simulation activation. Git/deploy proposals still pending.


## Latest checkpoint — timing clock bridge, 2026-10-15

Committed shared callback and CA4-101 changes at user request as signed f182a37,
feat: align V3 recurrence contracts and share callback fault isolation. Clean before
this slice. Planning clean/read-only at 0b82d61, Layer 0 §3.1/§3.5/§4.4/§13 and
fault/diagnostic sections checked. Interval-only CronEntry scope is unchanged.

Added adapters/ha/clock_source.py SystemClockSource for sequential raw UTC/monotonic
host capture; runtime/timing_clock.py TimingClock uses explicit source, CycleClock,
scheduler, observation and re-arm-fault ports. Each comparison samples once and
re-arms civil jobs from its exact raw wall; execution reads change no baseline.
Observer receives classification/gap intents before scheduler effects. Tests compose
the periodic entry point with an ordinary 60-second IntervalRecurrence, outside a
cycle, without duplicate jump detection. Actual continuity writer is not created.

Found/fixed an actual scheduler safety defect: failed re-arm used to retain a stale
pre-correction timer that could execute before corrected wall due. Reproducer failed
before fix. rearm_wall_clock now returns per-job immutable failures, cancels failed
old arms, continues other civil jobs, and leaves elapsed untouched; bridge reports
each failure with comparison/job context. Normal registration failure still preserves
its valid old arm. No retry/fallback policy invented. All runtime callers inspected.

502 V3 tests pass, 16 new, seed3145; Ruff lint/format, mypy/diff pass. Evidence in
TIMING_CLOCK_BRIDGE.md. Fresh mutmut on three affected modules: 168 generated,
156 killed, 12 equivalent generic-error-prose survivors, no timeout/error/skipped;
exact diffs in TIMING_CLOCK_MUTANT_REVIEW.md. Three frozen-result supplement mutants
killed by mutation_timing_clock.py, clean baseline. Default scope thirteen modules.
No new dependency, timing threshold or policy; no HA/live/ARM/deploy claim.

New bridge/fix remains uncommitted; last signed f182a37. Observe/report ports require
prompt non-raising in-memory effects/logging/queuing, not waiting for storage. Their
actual runtime/HA implementations, durable gap state/acknowledgement, continuity
watermark worker, standing configuration persistence and calendar staging remain
future work. Sequential host capture is not an atomic clock pair. A gap completion
intent never certifies durable acknowledgement.

### Exact next action

Review/commit this bridge slice when requested. Continue with concrete Layer-0
continuity metadata ownership and persistence contract before wiring real durable
gap/periodic watermark effects; alternatively the next agreed foundation contract.
Actual HA bootstrap/shutdown and fault publication need their own bounded integration
slice. Preserve shared 60-second CronEntry ownership, CA4-98/99 references and CA4-101
interval-only scope. Git/deploy proposals remain pending developer review.


## Latest checkpoint — observation coverage foundation, 2026-10-15

Committed verified clock/scheduler bridge and safe failure handling at user request
as signed 6a60bd5, feat: connect V3 clock observations to safe scheduler rearming.
Clean before this slice. Planning clean/read-only 0b82d61, L0 §4.4 continuity value,
required-stream composition and dependency registry checked. Older bridge-uncommitted
notes are superseded.

Added contracts/observation.py with closed ObservationCoverageStatus/ObservationGapReason,
validated frozen ObservationCoverage, and combine_observation_coverage(process,
required_streams=()). Complete/incomplete field invariants, exact closed reason shape,
ASCII order/distinctness and canonical missing instant validated. Composition unions
reasons and keeps earliest missing instant, revalidating reconstructed inputs.
Process result is mandatory even for zero required streams; known gaps cannot be
healed by complete streams. No clipping, endpoint or retention policy is invented.

541 V3 tests pass, 39 new, seed3145; Ruff lint/format, mypy and diff pass. Five-method
evidence in OBSERVATION_COVERAGE.md. Fresh mutmut: 115 generated, 67 killed, 48 generic
error-prose equivalents, no timeout/error/skipped; exact diffs in
OBSERVATION_MUTANT_REVIEW.md. Three supplemental observation mutations killed with
clean baseline (frozen result, dropped declared reason, accepted unknown reason).
A rejected collection-error probe was not counted as a behavioral kill. Default
scope fourteen modules. No new dependency, policy or SQLite schema; no live/HA/ARM/
durable gap acknowledgement/deploy claim.

New coverage slice remains uncommitted; last signed 6a60bd5. Its inputs must already
cover the same request and be clipped to it, with only required streams selected.
This algebra does not certify trusted metadata, store gaps, select interval endpoints,
resolve latest state availability, evaluate retention or acknowledge writes. Those
belong to the future timeline/read implementation. HistoricalReadResult and HouseFact
assembly remain unimplemented.

### Exact next action

Review/commit this value/composition slice when requested. Continue the bounded
Layer-0 observation timeline/read path: derive request-clipped process/stream coverage
from specified gap and durability state before connecting SQLite writer/acknowledgement.
Read current §4.1/§4.4/§4.6 and dependencies; surface ambiguous endpoint cases instead
of choosing silently. HA lifecycle/diagnostics, watermark writer and standing config
persistence remain future work. Preserve interval-only CronEntry and current clock
rules. Git/deploy proposals remain pending developer review.


## Latest checkpoint — historical intervals and critical review, 2026-10-15

Committed observation coverage at user request as signed 0cc0929, feat: add V3
observation coverage contracts and conservative composition. Clean before this slice.
Planning checked clean/read-only 0b82d61, L0 §4.4/§13 and timing §3.1/§3.5.

Added contracts/history_intervals.py: explicit bounded canonical endpoints and inclusion
flags; point/empty intervals on microsecond grid; exact intersection or None. Inputs
revalidated, endpoint convention never chosen implicitly. This is geometry for later
request-clipped gap evaluation, not durable-gap/metadata assessment or a complete
historical read. No open-gap closure or write acknowledgement is inferred.

Then performed requested critical review of 0cc0929,6a60bd5,f182a37,f92639a and timing
consumers/dependencies. Two confirmed defects fixed after 8 regression instances
failed: (1) timedelta.total_seconds float transport could shorten canonical duration;
new shared _countdown uses integer µs + least non-early float, no due/Window change;
(2) past year-1 local candidate could overflow UTC and hide a valid next-week start;
civil past-candidate prefilter avoids conversion and retains physical UTC fold check.
Updated four old tests to exact Fraction transport bounds rather than binary nominal
float equality; no approximate tolerance. Full report CRITICAL_REVIEW_20261015.md.

Third reproduced case needs spec decision: forward correction while old backward
floor holds has different new-gap completion for cycle vs periodic detection.
Developer approved prompt clarifications/PERIODIC_FORWARD_GAP_DURING_FREEZE.md.
ClockGap/CycleClock unchanged pending handoff; no hidden xfail or product policy.

587 V3 tests pass, seed3145; lint/format/mypy/diff pass. Five-method evidence in
HISTORY_INTERVALS_AND_REVIEW.md. Fresh mutmut on three affected modules: 364 generated,
291 killed, 5 known civil-search timeouts, 68 reviewed equivalents, exact diffs in
HISTORY_INTERVAL_REVIEW_MUTANTS.md. Supplements: 5 interval (including property logic
excluded by mutmut) and 2 weekly occurrence mutants killed, clean baselines. Default
scope fifteen modules. No new dependency/policy/live HA/ARM/SQLite/deployment claim.

New interval geometry/review fixes/prompt remain uncommitted; last signed 0cc0929.
HA lifecycle/diagnostic ports, SQLite writer, durable metadata/acknowledgement and
full history assessment remain future work. Review is scoped local evidence, not
proof of full engine integration or performance.

### Exact next action

Deliver approved prompt to Claude via developer; obtain normative forward-periodic-
under-freeze rule before changing that gap path. Review/commit current geometry and
review fixes when requested. Continue request-scoped observation assessment only
from explicit endpoint/trust/durability inputs; do not infer empty history or continuity
from missing metadata. Preserve interval-only CronEntry and no generic weekly lifecycle.
Git/deploy proposals remain pending developer review.


## Latest checkpoint — CA4-102 per-correction clock gap end rule, 2026-10-15

User-approved CA4-102 implemented from the planning working copy on feat/v3-planning,
base 0b82d61 with uncommitted spec/registry/backlog/review changes. Read Layer 0
§3.5 (Corrections while the floor holds and periodic detection), §10, §13, review
CA4-102 and backlog entry. No planning edits; do not describe this as a committed
CA4-102 spec revision. Clarification PERIODIC_FORWARD_GAP_DURING_FREEZE.md is resolved.

CycleClock.compare now selects frozen-floor waiting only for backward AND behind,
matching next_cycle. ClockGap.finish retains the end rule fixed at opening: a
non-frozen-mode gap ends at the first later cycle even when frozen; frozen-mode gaps
wait until wall strictly exceeds that cycle's floor. Later corrections do not change
an earlier gap's mode or boundaries. Boundary intents remain immutable and do not
acknowledge persistence. No changes to threshold, due/basis, re-arm or elapsed waits.
Call-site search found no runtime consumer of the removed promotion outside clock.py;
updated the old test expecting promotion. TimingClock exposes intents without storing
or closing gaps; actual gap ownership/persistence/diagnostic delivery remain pending.

Before the fix: 5 new regression/property instances failed, 40 passed. With the fix:
633 V3 tests pass, seed3145; focused clock suite 101 passed. Decision table, BVA,
MC/DC and generated sequence evidence: testing/CYCLE_CLOCK.md. Fresh scoped clock.py
mutmut: 216 generated, 199 killed, 17 reviewed equivalents; no timeout/error/untested.
Five supplemental threshold/frozen-decorator mutations killed with a clean baseline.
Exact survivor diffs and reproduction: testing/CYCLE_CLOCK_CA4102_MUTANT_REVIEW.md.
Ruff lint/format, mypy and diff hygiene pass. No dependency/schema/policy/deploy change.

Last signed commit remains 0cc0929. CA4-102 changes AND preceding interval geometry/
critical-review work remain uncommitted; user explicitly requested no commit here.
See Git status for the complete existing dirty set; preserve the earlier work.

### Exact next action

Review the CA4-102 patch and commit only when requested. Resume the bounded Layer-0
request-scoped observation assessment using explicit endpoint/trust/durability inputs,
reading current §4.1/§4.4/§4.6 and dependencies first. The periodic-forward gap question
is closed by CA4-102; do not seek another product decision for it. SQLite writer,
durable acknowledgement, runtime gap manager and HA lifecycle remain future work.
No generic weekly lifecycle; Git/deploy proposals still await developer review.


## Active slice — request-clipped known observation gaps

Committed the preceding work as signed 6cf839b at developer request; clean after commit.
Implement contracts/observation_gaps.py and behavioral tests using L0 §4.4/§13 and
explicit HistoryInterval geometry. Scope: immutable known gap interval/reason plus exact
request clipping, preserving independent records. This does not select required streams,
certify metadata trust/acknowledgement, assign first_incomplete_at or produce a full
HistoricalReadResult. Planning stays read-only at 0b82d61 plus working-copy CA4-102.


## Latest checkpoint — known observation gap clipping, 2026-10-15

At developer request committed all previously verified work as signed 6cf839b,
feat: add V3 history intervals and correct timing boundary semantics. Included interval
geometry, countdown precision/year-1 weekly review fixes and CA4-102, with evidence and
handoff files. Clean after commit; 633 tests rerun before it.

Continued with contracts/observation_gaps.py: frozen ObservationGap(interval,reason)
and clip_observation_gaps(request,gaps). Reuses HistoryInterval intersection and closed
reason validation; clips bounded known gap evidence to an explicit request. Preserves
order/multiplicity/reasons, rejects malformed/reconstructed inputs even when outside or
empty, and never turns no intersections into a completeness claim. No scope selection,
open-gap extent inference, trust/acknowledgement or first_incomplete_at assignment.
No new persisted record/API schema, dependencies or product policy introduced.

Planning remains read-only at 0b82d61 with uncommitted CA4-102 spec changes. Read owning
§4.4 and §13 plus §4.0/§4.3/§4.6 separation and independent clock-gap rules. Added
58 tests: decisions, boundary/point/empty/calendar extremes, delegated MC/DC endpoint
pairs, frozen/malformed inputs and generated finite-set oracle/idempotence. Full V3
691 passed, seed3145; Ruff lint/format, mypy22 and diff hygiene pass. Fresh scoped
mutmut:52 generated,40 killed,12 generic-message equivalents, no other outcomes;
individual diffs in testing/OBSERVATION_GAP_CLIPPING_MUTANTS.md. Supplemental frozen
record mutation killed after clean baseline. Default scope sixteen modules. Evidence
and reproduction: testing/OBSERVATION_GAP_CLIPPING.md. No HA/ARM/SQLite/deploy claim.

Clipping source/tests/supplement runner, mutation config, README/evidence/handoff changes
remain uncommitted; parent is 6cf839b. Prior CA4-102/geometry/review work is committed.

### Exact next action

Review/commit this clipping slice when requested. Continue request-scoped observation
assessment from explicit metadata-trust, durable boundary and required-stream inputs.
Use clipping as geometry only; an empty clipped tuple cannot certify continuity.
Read current §4.4/§4.6 and endpoint contracts before assigning first_incomplete_at or
building HistoricalReadResult; surface any unresolved case rather than choosing a rule.
SQLite writer/acknowledgements, process/stream timeline ownership, baseline validity,
HA lifecycle and complete historical read assembly remain future work. CA4-102 is
resolved; no generic weekly lifecycle. Git/deploy proposals remain pending review.


## Active slice — observation coverage assessment

Committed clipping as signed d965470 at developer request; clean after commit.
Implement pure coverage assessment from explicit bounded gap evidence and a mandatory
metadata-trust input, reusing clipping and existing ObservationCoverage composition.
Read planning L0 §4.4/§13 and dependency separation; no planning edits.


## Latest checkpoint — observation coverage assessment, 2026-10-15

Committed the previous clipping slice at developer request as signed d965470,
feat: clip known V3 observation gaps to historical requests. Clean after commit;
691 tests rerun before it. No planning edits. Initially read 0b82d61 plus pending
CA4-102; final planning check clean at 37986ea (CA4-102 committed concurrently by
Claude). SHA-256 of spec/registry/backlog/review unchanged from the reviewed inputs.

Extended contracts/observation_gaps.py with assess_observation_coverage(request,gaps,
metadata_trustworthy=...). Required trust is an explicit non-defaulted boolean from
the future timeline owner. Known original extents are request-clipped; reasons are
unioned/sorted, earliest missing canonical instant retained. §4.4's already-open-gap
exception uses request start; otherwise excluded lower bound advances exactly 1us
inside the nonempty intersection. Unknown metadata (flag False or intersecting
unknown reason) uses request start and preserves other known reasons. Original extents
must be passed, not pre-clipped gaps, to preserve the already-open distinction.

A private shared generator retains original gap and intersection for both clipping
and assessment; all inputs are still validated even if trust is already unknown.
One linear pass and a bounded reason set/one first instant; no sorted gap list, I/O
or storage access. Process/required-stream calculations compose through the existing
combine_observation_coverage. No producer availability, scope selection, durable proof
or gap end acknowledgement is inferred; the owner must supply exhaustive evidence.
No HouseFact/history record assembly, SQLite schema or HA contract changes.

54 new assessment instances + 58 unchanged clipping instances pass. Full V3:745 passed,
seed3145; Ruff lint/format51files, mypy22sources, diff hygiene pass. Fresh scoped mutmut
on observation_gaps.py:110 generated,94 killed,16 reviewed TypeError-prose equivalents,
no timeout/error/skipped/untested. Existing frozen-gap supplement killed after clean
58-test baseline. Evidence: testing/OBSERVATION_ASSESSMENT.md; exact surviving diffs:
testing/OBSERVATION_ASSESSMENT_MUTANTS.md. Default scope remains sixteen modules.
No dependencies/policies changed; no HA/ARM/SQLite/live/deploy claim.

Assessment source/test/evidence/README/handoff remain uncommitted; parent d965470.
Earlier clipping/CA4-102/interval/timing review work is committed. Git status is the
complete dirty inventory; no unrelated modifications were found.

### Exact next action

Review/commit this assessment slice when requested. Next connect explicit continuity
boundary/acknowledgement state to the bounded evidence and required trust input; read
current §3.5/§4.4/§4.6 and dependencies before defining pending/open extents. A clock
gap end intent alone cannot certify complete coverage. Keep source unavailability,
process gaps and post-overflow baseline validity separate; never restore an older
available fact over a newer unavailable one. Concrete SQLite writer/transaction
schema, watermark advancement, full HistoricalReadResult and HA lifecycle remain
future work. No generic weekly lifecycle; Git/deploy proposals still await review.


## Active slice — clock-gap durability projection

Committed assessment as signed f628736; clean after commit. Read planning 37986ea
L0 §3.5/§4.4/§4.6. Implement storage/clock_gaps.py and tests: explicit independent
opening/closing durable proof, caller-declared endpoints, conservative request coverage
while a closing intent is unconfirmed. This is a pure per-gap contribution, not a
SQLite writer or an overall process-continuity certificate. No planning edits.


## Latest checkpoint — clock-gap durability projection, 2026-10-15

Committed prior assessment at developer request as signed f628736, feat: assess V3
observation coverage from explicit continuity evidence. Clean after commit;745 tests
rerun before it. Planning checked clean/read-only 37986ea, owning §3.5/§4.4 and ordered
continuity metadata §4.6; no planning edits.

Added storage/clock_gaps.py: frozen ClockGapBoundaryReceipt and ClockGapDurability,
plus clock_gap_observation_coverage(request,durability). Receipts correlate exact
owner-assigned gap id, opening/closing side, canonical instant and inclusion flag.
Bare proof booleans rejected as insufficient against cross-gap/stale-end receipts.
This is an internal calculation interface, not a chosen SQL record or actual receipt
issuer. Future owner ensures unique ids; writer issues receipt only after durable
success. Snapshot validation rejects unmatched/malformed proof, including closing
proof for no closing instant. Out-of-order receipts remain representable.

A missing closing receipt cannot turn a pending end into historical completeness:
project potentially open extent through request end. A known open gap keeps clock
reason; absent opening proof or pending closing proof also adds unknown metadata,
using existing conservative assessment. Exact closing proof allows only this gap's
restriction to end at its declared boundary. Caller must still combine mandatory
process coverage and every other relevant gap/required stream; unrelated unknown
process metadata cannot be healed. Endpoint policy stays explicit, no state fallback.
Revalidation precedes early empty/before-gap returns. Fixed work per gap, two receipt
slots; no I/O, runtime queue, live state mutation or SQLite schema introduced.

56 new focused instances (including actual CycleClock CA4-102 independent-gap sequence)
and full V3:801 passed,seed3145. Ruff lint/format54files,mypy23sources,diff pass. Fresh
mutmut scope clock_gaps.py:205 generated,165 killed,40 reviewed generic error-prose
equivalents; no timeout/error/skipped/untested. Initial behavioral survivor prompted
malformed/reversed pending-end tests and a fresh uncached rerun. Both frozen-decorator
supplements killed after clean 56-test baseline. Default scope seventeen modules.
Evidence: testing/CLOCK_GAP_DURABILITY.md and CLOCK_GAP_DURABILITY_MUTANTS.md. No new
dependency/policy/HA/ARM/SQLite/live/deploy claim.

Current durability source/tests/supplement/config/evidence/README/handoff uncommitted;
parent f628736. Prior assessment/clipping/CA4-102 work is committed.

### Exact next action

Review/commit this slice when requested. Continue ordered persistence accounting and
writer integration so actual committed boundary results can issue matching receipts;
read current §4.2/§4.4/§4.6 and atomic cycle marker/barrier rules before implementing
that owner. Track all accepted facts, independent audit items and durable loss
boundaries through the full barrier, not merely a largest received ordinal. Do not
mint receipts on queue admission or callbacks before commit, and do not derive gap
ids from timestamps. SQLite schema/worker, watermark advancement, process/stream
journal ownership, overflow baseline validity and full HistoricalReadResult remain
future work. Git/deploy proposals still await review; no generic weekly lifecycle.


## Active slice — continuity prefix accounting gate

Committed clock-gap durability as signed 956039d; clean after commit. Planning
37986ea read-only; owning L0 §4.4 plus atomic cycle markers §4.1/§4.2 and full
overflow closure boundary §4.6. Implement pure accounting of complete accepted-ticket
ranges: pending writes/loss declarations, holes and producer blockers cannot be
bypassed by a later acknowledgement. No receipt issuance, durable watermark write
or payload queue is introduced. Snapshot assembler/writer remain future work.


## Latest checkpoint — continuity prefix accounting gate, 2026-10-15

Committed previous clock-gap durability at developer request as signed 956039d,
feat: guard V3 clock gap coverage with matched durable receipts. Clean after commit;
801 tests rerun before it. Planning checked clean/read-only 37986ea; read owning
§4.4 and dependency atomic-cycle §4.1/§4.2 and full overflow closure §4.6. No spec edits.

Added storage/continuity_accounting.py: frozen ContinuityAccountingBarrier and
DurabilityRange plus continuity_barrier_accounted. This checks complete contiguous
accounting of all accepted positions after an already-proved prefix through the
chosen target. Outcomes pending/written/loss_pending/loss_declared remain distinct;
only durably declared loss is resolved, not claimed as written payload. A later
acknowledgement cannot heal an earlier missing audit/fact/boundary proof. Unknown
inventory and known producer audit-construction failure at/before the barrier block.

Internal positions belong to one process-local coordinator, not a new AppendOrder
or persisted schema. Future owner must assign all acceptances and derive exact
uniform ranges from matched durable results; never infer a range from sparse min/max
receipts or a prior prefix from the largest receipt/time. Sorted disjoint ranges give
one-pass constant-extra-memory checking without enumerating tickets, sorting or
retaining payloads. Old/future entries are validated but not re-accounted. The gate
does not own ranges, advance/write a watermark or certify whole observation coverage.
Queue/loss inventory and range assembly remain to implement, without a second queue.

66 focused instances, full V3:867 passed,seed3145. Ruff lint/format57files,mypy24sources,
diff pass. PBT found a development bug with a pending range straddling previous=target;
two literal tests failed before excluding its empty clipped intersection. Fresh
mutmut scope continuity_accounting.py:138 generated,97 killed,41 equivalents (40 error
prose,1 redundant equality fast path), no timeout/error/skipped/untested. Initial
continue->break survivor prompted a later-invalid-input test and fresh uncached rerun.
Both frozen declarations removed by supplements were killed after clean 66-test baseline.
Evidence: testing/CONTINUITY_ACCOUNTING.md and CONTINUITY_ACCOUNTING_MUTANTS.md.
Default mutation scope eighteen modules. No dependency/policy/SQLite/HA/ARM/deploy claim.

Accounting source/tests/supplement/config/evidence/README/handoff remain uncommitted;
parent 956039d. Previous durability, observation assessment and clipping are committed.

### Exact next action

Review/commit this accounting gate when requested. Continue the real persistence owner:
assemble ranges from matched committed writer receipts and bounded acceptance/loss
inventory, then write the continuity watermark only after its complete chosen boundary
is accounted. Read current §4.2/§4.4/§4.6 and atomic marker/HA-intake contracts first.
Include independent audits and later same-cycle DAG facts; account an accepted item as
lost only after its loss declaration is durable. Preserve process-local sequence
namespace and receipt correlation across callbacks/restarts. No SQLite schema/worker,
range assembler, actual watermark write, process/stream owner or HistoricalReadResult
assembly exists yet. Git/deploy policies remain proposals; no generic weekly lifecycle.


## Active slice — SQLite transaction boundary

Committed accounting as signed 671f3b4; clean after commit. Planning37986ea read-only.
Implement real SQLite WAL/FULL worker-owned transactions, returning results only after
COMMIT; validate event-loop/thread ownership and fail closed on transaction uncertainty.
No fact schema, retry queue or HA lifecycle is chosen. Explicit busy timeout supplied
by owner; no new retry policy. Test real on-disk atomicity and injected failure stages.


## Latest checkpoint — SQLite transaction boundary, 2026-10-15

Committed accounting at developer request as signed671f3b4, feat: require complete V3
continuity prefix accounting. Clean after commit;867 tests rerun. Planning clean/read-
only37986ea, owning L0 §4.2/§4.4/§4.6 and marker/boundary dependencies checked. No edits.

Added storage/sqlite_transactions.py: SQLiteTransactionWriter(path,busy_timeout_ms=...),
run(operation),close(). Real native connection, verified WAL/FULL/native busy_timeout;
explicit SQL BEGIN IMMEDIATE/COMMIT/ROLLBACK with Python autocommit=True. Results return
only after successful COMMIT. Required integer busy_timeout_ms uses native representable
0..2147483647; no operational default/retry cadence/new Window semantics. Worker thread
ownership and no-running-event-loop guards enforce the I/O boundary. Host must supply
one dedicated worker and the existing bounded queue; no executor/queue is added here.

Failures discard the connection after best-effort explicit rollback; all cleanup errors
are preserved with original BaseException in an appropriate exception group. Commit
error can be uncertain, including durable rows but no returned result: no automatic
retry; future owner must reconcile stable operation identities. Normal close is
idempotent; nested transaction/close rejects. SQLite authorizer denies callback
transaction/savepoint control; a failing COMMIT-then-BEGIN regression first left a
partial fixture batch durable, then passed after guard. Warmed-cache control denial
also tested. Trusted internal callbacks must not disable guard/settings or publish
before run returns/leak connections. No application schema or real receipt issuer yet.

48 new focused instances, full V3:915 passed,seed3145. Actual temporary on-disk reads
prove isolation/atomic facts+fixture marker, real constraint rollback, lock handling,
failure stages and commit uncertainty. Dedicated single-worker executor test keeps
main event-loop callback available. PBT uses fresh databases and varied statement cuts.
Ruff lint/format60files,mypy25sources,diff pass. Fresh scoped mutmut:144 generated,
73 killed,71 reviewed equivalents (55 generic prose,11 SQL case,5 overwritten/private
setup variants); zero error/timeout/skipped/untested/interrupted. Three supplemental
SQL/publication mutations killed with clean48-test baseline. Default scope19modules.
Evidence: testing/SQLITE_TRANSACTIONS.md and SQLITE_TRANSACTIONS_MUTANTS.md, including
primary Python/SQLite API references and precise mutation limits. Runtime Python3.14.5,
SQLite3.53.1. No dependency/policy/live HA/ARM throughput/power-cut/deploy claim.

SQL module/tests/supplement/config/evidence/README/handoff uncommitted; parent671f3b4.
No production database/table was created; only temporary test fixtures. Prior gate,
clock durability, observation assessment/clipping work committed.

### Exact next action

Review/commit this SQLite boundary when requested. Continue concrete domain SQL schema
and operations: matched clock-boundary rows, operation-id reconciliation and verified
accounting ranges, then actual continuity-watermark transaction after full barrier
proof. Record schema/worker lifecycle rationale before costly choices. Re-read current
§4.2/§4.4/§4.6. Never auto-replay an uncertain commit without idempotence/reconciliation,
issue a receipt on queue admission, or use intake-only ordinals for full closure.
No real bounded retry owner, SQL fact/metadata schema, receipt issuer, range assembler,
watermark publication, HA lifecycle or HistoricalReadResult exists yet. SQLite backup
and checkpoint cadence remain future design. Git/deploy policies still proposals.


## Latest checkpoint — critical SQLite/continuity review, 2026-10-15

Developer requested commit then critical review. Reran all915 tests and diff check,
committed the nine SQLite slice files as 9207821, feat: add worker-owned V3
SQLite transaction boundary; clean immediately afterward. Planning37986ea clean,
read-only; re-read registry/workflow and L0 §4.1/§4.2/§4.4/§4.6 boundaries.

One confirmed P1 atomicity defect fixed: SQLite can roll back the whole transaction
without an explicit ROLLBACK statement. A callback catching that error could then
write in autocommit; the final ownership check was too late. Real native regression
first found a durable marker with no facts on baseline9207821, for both cold and
warmed SQL. The callback authorizer now denies preparation after transaction loss;
cached_statements=0 ensures reused SQL cannot bypass that compile-time check.
No new retries/schema/receipts or product policy. Cost: repeated SQL preparations
within a batch; actual Raspberry Pi throughput remains unmeasured. Trusted callback
constraints remain; this does not sandbox Python or connections deliberately leaked.

Decision table distinguishes caught ABORT (transaction remains valid) vs ROLLBACK
(transaction ended), with cold/warmed continuation. MC/DC isolates transaction loss
and explicit transaction control. New PBT varies prefix values, prior durable row,
warm state and execute/executemany/cursor paths. A first mutation run exposed cache
size1 as a real surviving defect seed; added same-SQL/new-key regression, proved it
fails on durable contents with cache1, then restarted mutation from a fresh directory.
Final full V3 suite:921 passed, seed3145; SQLite focused54. Ruff lint/format60files,
mypy25sources and diff check pass. Fresh scoped mutmut153 generated,82killed,
71 individually reviewed equivalents; zero errors/timeouts/skipped/untested/
interrupted. Five supplemental mutations killed with clean54-test baseline.
Evidence: testing/SQLITE_CRITICAL_REVIEW.md and SQLITE_CRITICAL_REVIEW_MUTANTS.md.
Prior mutation reports remain historical. Fix/tests/supplement/review evidence/
handoff and baseline-doc cross-reference are uncommitted on parent9207821.

No other confirmed defect in reviewed clock receipt correlation, continuity-prefix
proof, observation clipping/assessment. None of these pure constructors issues a
real SQLite acknowledgement. Future domain SQL owner must correlate durable receipt
identity and reconcile uncertain COMMIT outcomes; no fake queue-admission success.

### Exact next action

Review/commit this critical-review fix when requested, then continue the domain SQL
schema/operations and stable operation-id reconciliation, matched clock boundaries,
verified range assembly and continuity watermark transaction. Read current planning
first; record concrete schema/worker rationale before costly choices. Full-cycle
closure includes later DAG facts and independent audit items, not intake ordinals.
No schema, bounded queue/retry owner, real receipt issuer, watermark publication or
HA lifecycle exists yet. No deployment, V2 change or planning write was performed.
Git/deploy policies remain proposals.

## Active slice — real SQLite clock boundary writes

Review fix committed2449ea0 after921 tests; clean afterward. Planning37986ea clean,
read-only. Implement composable immutable clock-boundary SQL operations with stable
(gap_id,boundary) reconciliation and post-COMMIT publication via existing writer.
Read L0 §3.5/§4.2/§4.4/§4.6. Rationale and rejected storage choices recorded before
implementation in testing/SQLITE_CLOCK_BOUNDARIES.md. Expected files: new storage
module/tests/evidence/supplement, mutation scope, README and handoff. No generic
ledger, fact schema, watermark, queue worker, retention or HA lifecycle yet.


## Latest checkpoint — SQLite clock-boundary operations, 2026-10-15

Committed the critical-review fix at developer request as2449ea0 after921 tests
and diff check; clean immediately afterward. Planning37986ea unchanged/clean,
read-only; reviewed current L0 §3.5/§4.1/§4.2/§4.4/§4.6 and registry/workflow.

Added storage/sqlite_clock_gaps.py: prepare_clock_gap_schema SQL callback for staging,
ClockGapBoundaryWrite frozen/slots callable for composing inside writer.run with
other end-of-cycle SQL. New version-named STRICT clock_gap_boundaries_v1 table;
(gap_id,boundary) primary key, canonical UTC time and explicit inclusion. Reuse
ClockGapBoundaryReceipt validator at staging and application (including forged data).
Exact immutable replay reconciles an uncertain COMMIT; different time/inclusion
under the same identity rejects, leaving existing data unchanged. No mutable upsert,
ID allocation, automatic retries or generic operation journal. No result may be
published from inside the callback; writer.run must return successfully first.
The future owner must supply globally unique retained gap IDs and valid matched
ClockGap intents. Separate opening/closing rows allow independent/out-of-order proofs.
Rationale/rejected options recorded before coding in testing/SQLITE_CLOCK_BOUNDARIES.md.

39 focused instances, full V3:960 passed,seed3145. Real on-disk isolation and atomic
composition with fixture facts, rollback, immutable replay, explicit replacement-
writer reconciliation after COMMIT errors before/after actual commit, and downstream
coverage from genuine committed closing receipt. Boundary IDs include raw Unicode,
SQL quotes and NUL; no extra normalization/limits. BVA min/max canonical instants,
booleans, matching/1us-different time. Decision table/MC/DC and30-example dictionary
PBT. Ruff lint/format63files,mypy26sources,diff pass. Fresh scoped mutmut45generated,
33killed,12individually inspected generic-prose equivalents, zero errors/timeouts/
skipped/untested/interrupted; five SQL/frozen/slots supplements killed with clean39
baseline. Permanent scope20modules. New evidence SQLITE_CLOCK_BOUNDARIES.md and
SQLITE_CLOCK_BOUNDARIES_MUTANTS.md; prior mutation reports remain historical.

At the final check, planning HEAD was still37986ea but another session had started
uncommitted CA4-103 changes: Layer8 house map, its registry, overview/recap/backlog
and new review. Inspected the diff and review: no new L0–5 contract, no clock/SQLite
boundary impact. Planning was clean at task start, NOT clean at final check; no
planning files were edited by Codex. Re-read the live working copy on resumption.

Module/tests/supplement/evidence/pyproject/README/handoff are uncommitted on2449ea0.
No planning/V2/deploy/live HA/power-cut/ARM-throughput claim. No production DB created.

### Exact next action

Review/commit this bounded storage slice when requested. Continue domain batch
schema/operations for accepted facts and CycleCommitMarker, then verified receipt-
backed accounting ranges and the actual continuity-watermark write. Read current
planning first and record schema rationale before costly choices. Compose all cycle
facts/marker/continuity operations in one transaction rather than flushing each
boundary. Mutable operation replay needs its own stable identity/reconciliation;
this immutable boundary mechanism does not solve general replay. Future worker/queue
owner handles admission, acknowledgements and uncertainty; HA lifecycle, startup
timeline enumeration and retention/pruning remain unimplemented. No generic weekly
CronEntry lifecycle or V2 migration. Git/deploy policies remain proposals.

## Active slice — missing Location foundation for real fact batches

Clock SQL slice committed0c5a637 after960 tests; clean afterward. PlanningHEAD37986ea
has in-progress CA4-103 Layer8 changes, read-only. Re-read L0 §4.0/§4.1/§4.2 and
L1 §3/§5/§10: full HouseFact/Location/FactSource assembly is still absent. Complete
mandatory Location before introducing a fake generic fact storage record. Scope:
contracts/location.py, behavioral tests, evidence, semantic mutation supplement,
mutation scope, README/handoff. Rationale in testing/LOCATION.md precedes code.
No actual fact/marker SQL, source authority, registry resolution or HA lifecycle yet.


## Latest checkpoint — Location prerequisite for fact batches, 2026-10-15

Developer requested commit and continuation. Reran960 tests and diff check, committed
clock-boundary SQL slice as0c5a637; clean immediately afterward. PlanningHEAD37986ea
still has Layer8 CA4-103 house-map/registry/orientation edits, owned by the other
session. L0/L1 owning contracts unchanged. No planning writes by Codex.

Dependency check before real fact SQL found full HouseFact/FactSource/Provenance
assembly still absent. Implemented the mandatory Location prerequisite first, rather
than persist placeholders under a fact name. Read L1 §5/§10, L0 §4.0/§4.5 and registry
L1-LOCATION (no dependencies). No new specification choice or external dependency.
Impact/rationale written before code in testing/LOCATION.md.

contracts/location.py provides frozen/slots Location with exactly four declared
fields, ScopeKind and LocationKey aliases. Strict scope/payload/cardinality/nonempty
identifier validation; rooms requires frozenset of at least two IDs. Registry existence
is deliberately not checked here. Canonical key drives equality/hash; room-set order
is Unicode code point, with exact opaque IDs (no trim/case/NFC rewrite). Key JSON text
uses shared RFC8785 encoder; recovery validates arity/type/order/uniqueness and rejects
noncanonical persisted text. This is the specified key array/scalar subject format,
not a full HouseFact/object serializer or general JSON importer. Identity and encoding
revalidate reconstructed invalid Location values. Python hash is process-local and
must not be used as a durable fingerprint; canonical key JSON is the persisted form.

114 focused instances; full V3:1074 passed,seed3145. All32 scope/optional-field
combinations, cardinality0/1/2/3, exact Unicode ordering, malformed key/text recovery,
forged identity validation, follow-up scalar subject projection, two seeded PBTs.
Ruff lint/format66files,mypy27sources,diff pass. Fresh scoped mutmut177generated,
119killed,58individually reviewed equivalents (56 prose,1 redundant branch guard,
1 UTF-8 codec case), zero errors/timeouts/skipped/untested/interrupted. Five
frozen/slots/order/identity supplements killed with clean114-test baseline. Evidence:
testing/LOCATION.md and LOCATION_MUTANTS.md. Permanent mutation scope21modules.
New module/tests/supplement/pyproject/evidence/README/handoff uncommitted on0c5a637.

No actual fact/CycleCommitMarker SQL, full HouseFact construction, producer claims,
FactSource authority factory, Provenance or live current index exists yet. Previous
SQLite primitives remain available for composing the future batch. Do not mistake
this dependency slice for completion of the fact persistence milestone.

### Exact next action

Review/commit this Location slice when requested. Continue the remaining HouseFact
foundation (approved builder contract, source authority and provenance), then real
accepted-fact/AppendOrder/CycleCommitMarker schema and one end-of-cycle transaction.
Re-read L0 §5 and L1 §3/§4 before fixing source construction; authority must remain
non-forgeable. Read current planning working copy; do not invent restart uniqueness
or general replay rules for mutable batches. Watermark, verified accounting-range
assembly, bounded queue/worker, HA lifecycle, startup timeline and retention remain
unimplemented. No deploy, migration, generic weekly CronEntry or Git-policy approval.

## Active slice — source values and stable fingerprint

Location committedcdea575 after1074 tests/diff check, clean afterward. Planning now
f191d2c clean: CA4-103 committed, L0/L1 source contracts unchanged. Read L0 §5/§5.1/
§5.2, §4.0 and L1 §4. Implement source value shapes and fingerprint first; shape
validation grants no trust. Authority requires future generation/producer/HA boundaries.
Expected files: contracts/fact_sources.py, tests, evidence/supplement, mutation scope,
README/handoff. Rationale in testing/FACT_SOURCE.md precedes code. No full HouseFact,
Provenance, factory authority, fact/marker SQL or live HA in this slice.


## Latest checkpoint — source values and stable fingerprint, 2026-10-15

Committed Location at developer request ascdea575 after1074 tests/diff check;
clean immediately afterward. Planning nowf191d2c clean: CA4-103 committed, source
contracts unchanged. Read L0 §5/§5.1/§5.2 and §4.0 fingerprint plus L1 §4; registry
L0-FACT-SOURCE has no dependency closure. Planning remains read-only for Codex.

Added contracts/fact_sources.py: frozen/slots FactSource, ApplyStepSource and
FactSourceFingerprint; exact fact/action/actor literal vocabularies. The action
shape omits route_fingerprint and rejects fact-only/legacy kinds. Data defaults
match owning specs, including UUID4 safety net; production must explicitly mint
at origins and propagate causal IDs. Fingerprint extracts all six stable fields,
excluding correlation. Opaque metadata strings are preserved; no new format,
normalization, length or nonempty rule added to source fields declared only str.

validate_runtime_source_shape enforces closed types and mode: legacy always rejects,
kind=test or actor=test rejects production mode (default); explicit test_mode enables
isolated test shapes. This grants NO authority. Runtime owner/generation/verified
HA boundaries must assign/reassign kind, identity, actor, config/route and redact
before admission/storage/diagnostics. Fabricated admin fields can be well-shaped;
no trust flag/capability/authority proof is inferred from these dataclasses.

Internal review found a validation bypass via subclass-overridden __post_init__.
Three regressions first failed; explicit base-class validation fixed runtime shape
and fingerprint checks. Initial mutation exposed a real test gap for default
production-mode rejection; four regressions added and mutation restarted fresh.

169 focused instances, full V3:1243 passed,seed3145. Decision tables/MC/DC isolate
kind/actor/mode and optional-string cases; BVA None/empty/nonempty/invalid primitive,
exact vocabularies, immutable field sets, explicit causal propagation, forged/subclass
validation and two PBTs for correlation/configuration/route. Ruff lint/format69files,
mypy28sources,diff pass. Fresh scoped mutmut134generated,106killed,28individually
reviewed generic-prose equivalents; zero error/timeout/skipped/untested/interrupted.
18 supplemental frozen/slots/vocabulary/default mutations killed with clean169
baseline. Default scope22modules. Evidence testing/FACT_SOURCE.md and
FACT_SOURCE_MUTANTS.md. No dependency/policy/HA/deploy changes.

New module/tests/supplement/pyproject/evidence/README/handoff uncommitted oncdea575.
No source authority factories/verified ingress/generation binding/redaction adapter,
Provenance/full HouseFact builder, fact/marker SQL, queue/worker or watermark exists.
Earlier SQLite clock-boundary operations, Location and accounting primitives committed.

### Exact next action

Review/commit this source-value slice when requested. Continue Provenance and the
approved full HouseFact builder with the existing payload/evidence preparation,
Location, canonical instants and source values. Keep shape construction separate
from runtime source admission: authorization needs actual registered producer,
active composed generation and verified HA ingress; do not treat this validator
as its substitute. Re-read L1 §3/§4 availability/confidence/evidence rules and L0 §5
before coding; no arbitrary confidence formulas, sentinel sanitization kind or
new source authority is decided here. Then implement accepted-fact/AppendOrder/
CycleCommitMarker SQL as a single batch with stable replay/reconciliation. Mutable
batch identity/restart rules must come from owning contracts. No planning edits,
V2 migration, live deployment or generic weekly lifecycle; Git/deploy still proposals.


## Latest checkpoint — critical source/Location review, 2026-10-15

Committed source slice at developer request as0207174 after1243 tests/diff check;
clean immediately afterward. Planningf191d2c clean at task start, read-only.
Reviewed L1 §5/§10, L0 §4.0/§5/§5.1 plus serialization and SQLite clock-boundary
connections. Two reproduced P2 defects fixed; seven regressions failed first.

1. Location key used virtual post-init and identity operations trusted a virtual
key: malformed subclasses could identify/encode as casa, or a valid room could
present a false key. One owned _location_key helper validates via the base class
and derives canonical key from declared fields. Base property, inherited equality/
hash and scalar key encoder use it. Existing normal values remain byte-identical.
2. Source boundary accepted dataclass subclasses with extra actor_ref, proven to
serialize via the generic codec. Runtime shape now requires the concrete two source
classes; fingerprint extraction requires concrete FactSource. Existing concrete
inputs retain schema/behavior. No production callers were found. This tightens the
new boundary's accepted types, with no persisted/HA contract change. Source data
shape still grants NO authority; direct generic serialization is not admission.

New properties vary all Location scopes and overridden keys, and both source types/
modes/extra schema fields. Existing decision/BVA/MC/DC tables retained. Focused292
instances (Location120/source172), full V3:1252 passed,seed3145. Ruff lint/format70files,
mypy28sources,diff pass. Fresh two-module scoped mutmut339generated,253killed,
86individually reviewed equivalents (84 prose,1 guarded recovery widening,1 codec
case); zero error/timeout/skipped/untested/interrupted. Existing5 Location+18 source
supplements re-run,6 new virtual-dispatch/schema seeds killed with clean baselines.
Default mutation scope22modules unchanged. Evidence SOURCE_LOCATION_CRITICAL_REVIEW.md
and SOURCE_LOCATION_CRITICAL_REVIEW_MUTANTS.md; older source/Location evidence now
cross-references this checkpoint as historical. Updated Location supplement anchors.

No other confirmed defect in reviewed source vocabularies/modes/correlation/stable
fields, canonical key recovery or SQLite clock-boundary composition/reconciliation.
No claim of completed producer authority, redaction adapter, full HouseFact or HA.

At final planning check HEADf191d2c had another session's CA4-104 working changes:
L1 Topology passage/between-floor rules, L2 opening bindings, L8 map plus registry/
orientation/backlog and review. Read live changes: Location §5 and FactSource
contracts unchanged, no impact on these fixes. Planning is NOT clean at task end;
no Codex planning writes. Re-read working copy on resumption.

Review fixes/tests/Location supplement/new review supplement/evidence/handoff are
uncommitted on0207174. No dependency/policy/V2/deploy/live HA/ARM throughput changes.

### Exact next action

Review/commit these fixes when requested. Then continue Provenance/full HouseFact
builder using approved payload/evidence/Location/instant/source contracts. Keep
source admission shape distinct from actual verified producer/generation/HA ingress
authority and redaction. Re-read L1 §3/§4 and live planning first. Actual fact/marker
SQL, accepted prefix owner, bounded retry worker, watermark, startup timeline and
HA lifecycle remain unimplemented. No generic weekly lifecycle or V2 migration;
Git/deploy policies remain proposals. No further clarification was needed for these
contract fixes; no new specification rule was invented.


## Commit checkpoint — source/Location review fixes, 2026-10-15

Developer requested commit only. Verified the12-file review set matches the previous
handoff, reran all1252 tests (seed3145) and diff check. This commit records the two
review fixes, regressions, updated Location supplement, new semantic review supplement,
mutation evidence and handoff. Parent0207174; read git log -1 for the resulting hash.
Earlier uncommitted notes describe the pre-commit review state. No new behavior,
policy, planning edit, deployment or next implementation slice was added in this task.

Next task when requested: Provenance and the approved full HouseFact builder, after
reading current L1 §3/§4 and L0 §5. Source shape grants no authority; actual source
admission/redaction requires registered producer/generation and verified HA ingress.
Fact/marker SQL and HA integration remain pending. Recheck the live planning worktree
at resumption; CA4-104 was being changed by the other session during the review.


## Latest checkpoint — CA4-104 Topology handoff, 2026-10-15

Developer requested documentation synchronization only; no implementation or commit.
Implementation branch feat/v3-implementation was clean at c9b6c62. Planning branch
feat/v3-planning is clean at aa4455a (CA4-104/105 committed). Read planning AGENTS,
workflow/registry, L1 §7 and §10 topology acceptance, reviews/CA4-104.md and backlog
CA4-104, plus dependent L2 §2.4/§3/§9. The cited list was checked against normative
text. Planning was not edited. CA4-103/105 house-map work is for later, outside scope.

### Rules to apply when Topology is implemented

- Closed OpeningType: door, window, door_window, passage. A passage is passable,
  has no leaf or state, is always open and cannot be closed (archway/open-plan/
  open staircase). Its owner and other_side must both resolve to registered interior
  rooms. Reject outside, either exterior side, and any orientation. Consequently
  opening_faces_exterior is always False for an admitted passage.
- Derive one ResolvedConnection per door/door_window/passage and none for window;
  room_a is the opening owner and room_b equals other_side. Do not author a separate
  Connection, access_type or connection_type.
- Between two registered rooms on different floor_by_room values, admit only door
  or passage; reject window and door_window, including a window facing an interior
  room on another floor. Compare the existing derived floor_by_room only, no new
  cross-floor field. A closable staircase connection is a door, on any floor. A
  staircase may instead be an ordinary one-floor Room with its own openings/windows;
  a Room never spans floors.
- Keep canonical ordering, derived views, thermal-envelope/exposure rules and
  fingerprint membership unchanged; display_name stays outside semantic fingerprints.
  Passage contributes no exterior-facing exposure. Consult the full L1 §7 contract
  for existing window exposure rules rather than deriving new ones from this note.
- At L2 staging reject Actuator.opening_id or Sensor.related_opening_id referencing
  passage; it has neither an operable leaf nor opening state to observe.

### Acceptance evidence to implement later

1. Decision table: type × other_side (outside/interior/exterior) × orientation
   absent/present × same/different floor, with owner enclosure covered too; expected
   admission and derived connection. Floor comparison is not applicable to outside,
   which is not a Room; explicitly mark that case instead of inventing its floor.
2. MC/DC: isolate each passage condition (registered interior owner, registered
   interior opposite room, no outside, no exterior side, no orientation). Keep valid
   reference-resolution preconditions explicit when comparing condition pairs.
3. BVA: passage owned by exterior room; window toward an interior room on another
   floor rejected; door between floors valid. Include same-floor controls and
   passage across floors, plus orientation absent versus present.
4. PBT: every admitted passage has opening_faces_exterior=False; permuting openings
   preserves the canonical fingerprint. Preserve independent identity/order fixtures.
5. Mutation testing scoped to the Topology validator and its relevant consumers;
   record survivors/equivalence with the approved five-method testing workflow.

### Compatibility, evidence and exact next action

Source diff f191d2c..aa4455a changes L1 §7/topology acceptance; Location §5 is unchanged
and L0 source contracts have no diff. Inspected implemented Location/source modules
and package inventory: no Topology/Opening/registry implementation exists, and no
conflict with implemented contracts was found. No clarification prompt needed.
Only WORKING_CONTEXT.md changed. Verification: source/implementation comparison and
Git diff check; no runtime or mutation tests run for this documentation-only task.
The previous1252-test result belongs to the committed implementation, not a CA4-104
execution claim. This update remains uncommitted per developer instruction.

When development is requested again, resume Provenance/full HouseFact as previously
recorded; this handoff does not start the Topology slice. Before that future slice,
re-read live L1 §7/§10 and L2 staging rules and use the CA4-104 plan above. Recheck
planning HEAD/status on resumption. Git/deploy proposals and other implementation
limits remain as recorded in the preceding commit checkpoint.

## Active slice — Provenance and approved HouseFact builder

Continuing development without commit. Parentc9b6c62; preserve uncommitted CA4-104
context update. Planningaa4455a clean/read-only. Read L1 §3/§4/§5/§10 and L0 §5,
source fingerprint §4.0 and registry/workflow. Implement approved build_house_fact
with exact envelopes and bounded diagnostics, using existing payload preparation.
Rationale in testing/HOUSE_FACT_BUILDER.md precedes code. Expected new contract/tests/
supplement/evidence, mutation scope, README/handoff. No Topology, source authority,
SQL fact batch, queue worker or deploy. Existing payload functions remain unchanged.


## Latest checkpoint — Provenance and full HouseFact construction, 2026-10-15

Developer approved continuation, no commit request. Started with only prior CA4-104
WORKING_CONTEXT documentation dirty; retained it. Parentc9b6c62. Planningaa4455a
clean/read-only at start; read workflow/registry, L1 §3/§4/§5/§10 and L0 §5/§4.0.
Impact/rationale recorded before coding in testing/HOUSE_FACT_BUILDER.md. Topology
is not started; CA4-104 rules remain queued for that slice.

Added contracts/house_facts.py: frozen/slots HouseFact and Provenance with exact5/4
fields, one approved public build_house_fact entry point and FactBuildResult(fact,
diagnostics). Ordinary record constructors reject; factory internally assembles
only locally prepared payloads. Essential type/name/value/instant/location/source/
availability/confidence violations reject. Reused value freeze and evidence
preparation once each; invalid evidence alone becomes immutable empty mapping and
returns existing bounded PayloadDiagnostic. Omitted evidence differs from explicit
None (the latter is invalid and diagnosed). No raw invalid payload in diagnostics.

None confidence iff unavailable; primitive nonboolean confidence numbers must be
in finite[0,1], without coercion or overflow from huge ints. Integer0/1 preserved.
Unavailable value still validates/freezes and retains supplied content; consumers
must not read it as usable. Canonical metadata encodability validated; concrete
Location/source snapshots preserve opaque identities and causal ID with no UUID
regeneration. Production source-shape gate uses existing mode policy, explicit
isolated test_mode permits test sources, legacy always rejects. This grants no
authority: runtime producer/generation/verified HA ingress and redaction remain
required. Specific typed fact-value semantics belong to owning producers.

house_fact_canonical_bytes encodes exactly the five fields; where projects its four
Location fields with code-point-sorted room_ids, how keeps its four fields. No extra
identity/append/diagnostic fields. Fact/provenance equality/hash use shared canonical
bytes; True differs from1, while1/1.0 and signed zeros agree. No duplicate byte cache.
This full record equality is not the future write-on-change comparison, which must
exclude time/correlation/evidence and ignore unavailable semantic value as L0 §4.0 says.

110 focused instances, full V3:1362 passed,seed3145. Decision/BVA/MC/DC and two PBTs
cover hard/soft failures, confidence boundaries/nonfinite/bools/large ints, size
8191/8192/8193, immutable input detachment, opaque metadata/source copying, source
modes, all Location forms and canonical equality/hash. Ruff lint/format73files,
mypy29sources,diff pass. Fresh scoped mutmut233generated,189killed,44individually
reviewed prose equivalents; no errors/timeouts/skipped/untested/interrupted. First
run exposed two constant Provenance-hash test gaps; strengthened canonical hash
assertion and restarted fresh. Eleven frozen/slots/omission/policy/equality seeds
killed with clean110-test baseline. Default scope23modules. Evidence testing/
HOUSE_FACT_BUILDER.md and HOUSE_FACT_BUILDER_MUTANTS.md. No new dependency/policy.

New module/tests/supplement/pyproject/evidence/README/resume/context are uncommitted;
CA4-104 context update remains included. No SQL fact/marker write, decoder, state
acceptance index, source authority, bounded worker/queue, watermark or HA lifecycle.
No deployment, V2 migration, live HA or ARM-throughput claim. Planning not edited.

### Exact next action

Review/commit this builder when requested. Then implement the missing accepted-state
FactIdentityKey/FactChangeFingerprint contract and producer admission/order metadata
needed by real fact/CycleCommitMarker SQL. Read current L0 §4.0/§4.1/§4.2 and source
authority §5 first; record schema/replay rationale before storage changes. Do not use
full HouseFact equality as write-on-change, treat shape as authority, silently omit
returned diagnostics, or create a competing fact envelope. Generic JSON parsing
must not lose duplicate names/numeric-domain rules when fact decoding is added.
Topology remains a future slice governed by CA4-104 above; re-read planning on resume.
Git/deploy policies remain proposals. All current changes await developer commit.


## Active slice — state comparison primitives

Committed prior builder and CA4-104 notes as d921fd6 at developer request;
1362 tests rechecked. Planning aa4455a clean/read-only. Implement only pure
FactIdentityKey and FactChangeFingerprint extraction per L0 §4.0/§4.2, using
existing immutable builder outputs and stable-source projection. Rationale and
five-method plan in testing/FACT_STATE.md. No coordinator/index/SQL/events yet.


## Latest checkpoint — state identity and change comparison, 2026-10-15

Committed prior builder and CA4-104 handoff as d921fd6 at developer request;
1362-test baseline rechecked. Started clean. Planning aa4455a clean/read-only;
read AGENTS/workflow/registry, L0 §4.0/§4.2/§5.1/§13 and L1 §3/§4/§5.
Impact/implementation rationale precedes code in testing/FACT_STATE.md.

Added contracts/fact_state.py: exact2-field frozen/slots FactIdentityKey and
exact4-field FactChangeFingerprint, extracted through fact_identity_key and
fact_change_fingerprint from concrete builder outputs. Constructors blocked;
no competing fact validation or source-authority path. Keys use canonical
Location; WHAT/WHERE alone determine identity. Stable source, availability,
confidence and canonical value determine changes. Time/correlation/evidence
excluded. Unavailable value is not inspected and becomes None. Frozen record
values normalize recursively to immutable JSON field shapes; no float decoding
or coercion. Canonical equality/hash distinguish bool/number, equate1/1.0 and
signed zeros, and work for immutable mappings. No bytes/cache fields added.

51 focused cases, 1413 full V3 tests passed, seed3145; Ruff check/format76files,
mypy30sources, diff pass. Decision table varies every component independently;
BVA valid confidence endpoints/adjacent floats, numeric equivalence, depth2 and
Location forms. MC/DC: no compound Boolean decision introduced; explicit single
availability branch covered. Three reproducible PBTs. Fresh mutmut95generated,
79killed,16individually reviewed generic TypeError-prose equivalents; zero errors,
timeouts/skipped/untested/interrupted. Six decorator/semantic supplements killed
with clean51-test baseline. Evidence FACT_STATE.md/FACT_STATE_MUTANTS.md; default
scope24modules. No new dependency, policy or specification decision.

New code/tests/supplement/scope/evidence/README/resume/context remain uncommitted.
Only declared state consumers may call these primitives; they do not classify
emission kind or prove producer authority. No live current index, admission,
AppendOrder allocator, ordered queue, fact/marker SQL batch, source redaction,
HA lifecycle or deploy added. Forced new-epoch/global-reseed baseline writes
remain a future durable path, distinct from live transitions. No HA/live/ARM
throughput claim. Planning unchanged.

### Exact next action

Review/commit this comparison slice when requested. Continue with composed
producer admission/emission-kind ownership and coordinator ordering needed by
actual state/event acceptance, before fact/CycleCommitMarker SQL batching.
Read current L0 §4 (producer registration), §4.0/§4.2/§5 and owning dependencies;
record concrete staging/order design before coding. Events bypass state keys
and comparison; ordinary state compares against live current index; forced
durable baselines must not duplicate live buffer/subscriber transitions.
Validated read-query key construction is not implemented by this extraction API.
Topology remains later under CA4-104; Git/deploy proposals remain pending.


## Latest checkpoint — commit and critical fact-contract review, 2026-10-15

At developer request committed state comparison as50b9cc8, feat: add V3 state
identity and change fingerprints. Worktree clean after commit. Reviewed50b9cc8,
d921fd6 and Source/Location dependencies c9b6c62,0207174,cdea575 against clean
read-only planningaa4455a, L0 §4.0/§4.2/§5/§13 and L1 §3/§4/§5.

No confirmed correctness defect or new spec contradiction found in this scope.
Full report testing/FACT_CONTRACT_CRITICAL_REVIEW.md. Inspected tests, consumers,
existing mutation survivors and construction/equality/immutability paths. Re-ran
1413 V3 tests(seed3145), Ruff lint/format76files, mypy30sources and diff check:
all pass. Additional144-scenario cross-product probe includes finite float1e20,
max float/subnormal/safe-int endpoints, four Locations, availability and volatile
metadata; nested record/JSON equality and nested projection immutability pass.
No production code/test change, new mutation run, HA/live/ARM benchmark or deploy.

Only review report and handoff updates remain uncommitted; production code through
50b9cc8 is committed. Source authority/emission routing, validated read-query key
construction, current index, ordered admission/queue and fact/marker SQL remain
unimplemented; these limitations are not closed by the primitive tests. Planning
unchanged; Topology CA4-104 remains later, Git/deploy proposals remain pending.

### Exact next action

On development authorization continue composed producer ownership/emission-kind
admission and coordinator ordering before state/event acceptance and SQL batch.
Re-read live L0 §4/§4.0/§4.2/§5 and dependencies, and record concrete staging/order
design before coding. Preserve event bypass and forced-baseline/live-transition
separation. No clarification or regression fix is pending from this review.


## Active slice — staging fact-type claim validation

Committed review/handoff as1c8adbe at developer request. Planningaa4455a clean,
read-only; read L0 §4/§13 and L1 §3 plus workflow/registry. Implement bounded
FactTypeClaim grammar, matching, overlap and conflict validation in staging only;
share concrete-name validation with the existing builder. Plan recorded in
 testing/FACT_TYPE_CLAIMS.md. No runtime owner token or composed core registry yet.


## Latest checkpoint — fact-type claim staging primitives, 2026-10-15

Committed review/handoff as1c8adbe at developer request. Started clean; planning
 aa4455a clean/read-only. Read planning AGENTS/workflow/registry and authoritative
L0 §4 claim grammar/overlap/ownership/§13, L1 §3 naming rules. Rationale before
implementation in testing/FACT_TYPE_CLAIMS.md; no new product choice or policy.

Added contracts/fact_types.py with FactEmissionKind and immutable exact3-field
FactTypeClaim plus validate_fact_type, fact_type_matches, fact_type_patterns_overlap,
validate_fact_type_claims. Dotted glob has literal Unicode plus '*' within exactly
one nonempty segment; no regex operators/escapes or cross-dot wildcard. Staging
rejects overlapping patterns when owner or state/event semantic differs, accepts
same-owner/same-kind overlap, checks every pair including after equivalent pairs.
Uses finite product automata, iterative queue/visited states, quadratic maximum
states in segment lengths; all-star empty paths also have nonempty witnesses.
No recursive stack, invented pattern length or machine-speed threshold. Builder
now reuses one concrete-name validator; accepted names/error classes unchanged,
generic prose may differ. HouseFact fields/wire and existing comparison unchanged.

91 new focused cases,201 with builder; full V3:1504 passed(seed3145). Ruff
lint/format79files,mypy31sources,diff pass. Five-method evidence in FACT_TYPE_CLAIMS.md.
Decision8-row ownership/kind/overlap matrix and grammar boundaries, explicit MC/DC
witness probes,3 seeded PBTs (independent finite-language oracle/common witness/
self-overlap). Bounded-queue invariant tests check finite state domain/edge bound.
Fresh scoped mutmut380generated:302killed,75reviewed equivalents(72prose,3zip),
3timeouts. All3 exact timeout diffs killed separately by finite-product supplements,
not waived; final unequal-literal guard row added after campaign, source unchanged.
Initial continue→break survivor exposed a test gap: added later-conflict-after-
equivalent-pair test and restarted fresh campaign; mutant now killed. Five new
claim supplements and11 existing builder supplements killed with clean baselines.
Exact evidence FACT_TYPE_CLAIM_MUTANTS.md. Default scope25modules; no dependency.

New module/builder refactor/tests/supplement/scope/evidence/README/handoff remain
uncommitted. No complete reserved-core composition, static (type,Location) duplicate
validation, producer-specific admitted port or source authority/generation checks,
live current index, coordinator/AppendOrder, queue or fact/marker SQL added.
Helpers run only during staging; future runtime must consume pre-resolved bindings
instead of pattern lookup per fact. No HA/live/ARM benchmark/deployment claim.
Planning untouched; Topology CA4-104 later, Git/deploy proposals still pending.

### Exact next action

Review/commit claim primitives when requested. Continue composed producer staging:
include all mandatory core reservations, validate global static state claims and
resolve owner/emission kind into immutable producer bindings before any runtime
admission. Re-read live L0 §4/§5 plus L2 registration dependencies; do not confuse
equivalent type-claim overlap with duplicate exact (fact_type,Location) producers.
Only then wire state/event acceptance, coordinator order and fact/marker batches.
Preserve event bypass and forced-durable-baseline/live-transition separation.


## Active slice — composed producer staging

Committed fact-type claim slice asf5f2369 at developer request. Planningaa4455a
clean/read-only. Implement pure mandatory-core/static-state composition and staged
concrete type bindings, with explicit known room/zone ID snapshots. Impact/test
plan in testing/PRODUCER_STAGING.md. No authority token or running producer/index.


## Latest checkpoint — composed producer claims, 2026-10-15

Committed claim primitives and evidence asf5f2369 at developer request; worktree
clean before this slice. Planningaa4455a clean/read-only. Read AGENTS/workflow/
registry, L0 §4/§4.0/§5.1/§13, L2 §2.3 and L1 §5. Impact/rationale recorded
before code in testing/PRODUCER_STAGING.md. No new product/policy decision.

Added runtime/producer_staging.py: immutable StaticStateClaim, factory-only
ComposedFactProducers and FactTypeBinding. compose_fact_producers always adds all15
core reservations, validates namespace ownership/emission overlaps, rejects every
duplicate static(fact_type,canonical Location) even for the same owner, verifies
concrete declaration owner/state-kind and resolves Location references against
explicit immutable candidate room/zone ID sets. Owns concrete Location snapshots;
subclass key overrides cannot hide duplicates. Type declarations are copied,
outputs retain only immutable tuples. Failed candidates publish/mutate nothing.

Staging-only resolve_type produces concrete owner/state-event metadata for future
producer-specific ports. Namespace lookups stay outside fact evaluation. Binding
is not a bearer capability, source trust, actor verification or active-generation
proof. Core reservations do not instantiate producers. Room/Zone definitions,
producer-specific legal scopes and Sensor/Fusion ID uniqueness remain their owners.
Inventories must come from the same candidate's registry snapshots.

63 focused cases,1567 full V3 passed(seed3145). Ruff lint/format82files,mypy32sources,
diff check pass. Five-method evidence PRODUCER_STAGING.md: reservation/conflict/
location/duplicate decision tables and boundary cases,3 seeded PBTs. No compound
Boolean expression introduced; MC/DC marked specifically not applicable rather
than conflated with sequential guards. Reused glob/Location logic unchanged.
Fresh mutmut213generated,149killed,64individually reviewed prose-equivalent
survivors; no errors/timeouts/skipped/untested/interrupted. Initial inventory-
encoding survivor exposed a masked test: isolated inventory checks with no static
producer and added zone case; restarted fresh, mutant now killed, source unchanged.
All23 semantic supplements killed with clean63-test baseline:15 reserve omissions,
2 owner/kind changes,6 immutable/slots decorators. Exactdiffs PRODUCER_STAGING_MUTANTS.md.
Default scope26modules. No dependency, HA public contract or persisted schema change.

New source/tests/supplement/scope/evidence/README/handoff remain uncommitted.
No verified-source admission/generation lifecycle, runtime producer port, live
index, cycle ordering, durable queue, fact/CycleCommitMarker SQL or HA wiring.
No V2 migration, live HA, ARM-throughput or deployment claim. Planning unchanged;
Topology CA4-104 later, Git/deploy proposals remain pending.

### Exact next action

Review/commit this staging slice when requested. Continue concrete producer-specific
admission/ports tied to the active composed generation and coordinator ordering,
using these pre-resolved declarations. Read current L0 §4/§4.0/§4.2/§5 and cycle/
generation rules; record lifecycle/authority/order design before code. Do not trust
owner/source strings from external facts, treat staging metadata as authority, or
add pattern lookup per emitted fact. Initial core/static concrete outputs can be
bound at staging; future dynamic Layer7 lifecycle remains outside implemented scope.
Preserve event bypass and forced-durable-baseline/live-transition separation.


## Active slice — composed generation value prerequisite

Committed producer staging as66f885b at developer request. Planningaa4455a clean,
read-only. L0 §4.7 makes durable manifest activation the authority for the next
runtime fence. Implement the missing exact manifest/reference value contract
first; rationale in testing/COMPOSED_GENERATION.md. No activation or trust flag.


## Latest checkpoint — composed generation record prerequisite, 2026-10-15

Committed producer composition as66f885b at developer request, started clean.
Planningaa4455a clean/read-only. Read AGENTS/workflow/registry, L0 §4.7/§5.1/§5.2,
L2 §2.5 and L0-COMPOSED-GENERATION dependency closure: L1-EVIDENCE-INSTANT and
L0-CYCLE-INSTANT (L1 §4, L0 §3.5). The next runtime admission fence needs the durable
active-composition contract; implemented its missing value records first, before
introducing active-generation authority. Impact in testing/COMPOSED_GENERATION.md.

Added contracts/generations.py: ConfigurationLayer closed vocabulary,
LayerGenerationRef exact3fields and ComposedGenerationManifest exact7fields, both
frozen/slots. Manifest requires exactly one reference per layer2..layer6 in
canonical order; no silent sorting. Requires concrete references, revalidates their
metadata, accepts immutable dependent-id tuples and canonical UTC effective_at.
Primitive Unicode metadata is preserved; previous id optional. No digest format,
identifier grammar, parent existence or dependent-id ordering rule invented.
Shared canonical encoder serializes configuration records; no HouseFact fields or
PersistedProjection depth/8KiB limits applied to configuration history.

75 focused,1642 full V3 passed(seed3145); Ruff lint/format85files,mypy33sources,diff
pass. Decision/BVA order/cardinality/vocabulary/metadata/time cases and2 seeded
PBTs; no compound Boolean decision, MC/DC explicitly inapplicable to this module's
single guards. Fresh mutmut47generated,23killed,24individually reviewed error-prose
equivalents, zero errors/timeouts/skipped/untested/interrupted.12 semantic supplements
killed with clean75-test baseline:4 immutable/slots,4 canonical-order swaps,1 unknown
layer,3 skipped validation calls. Rejected collection-error seed is not a kill;
an initial property-list fixture failed clean baseline and was corrected before a
fresh campaign. Two nested-reference cases added after campaign, source unchanged.
Evidence COMPOSED_GENERATION.md/COMPOSED_GENERATION_MUTANTS.md. Scope27modules.

New source/tests/supplement/scope/evidence/README/handoff are uncommitted. No new
policy/dependency/HA public contract or existing persisted-schema change.
Manifest construction is only shape validation: it does not prove a durable
commit, authenticated actor, actual digest, parent chain, cycle-clock origin or
active status. Manifest writer/activation, impact confirmation, verified source/
generation admission, actual producer ports, current index, cycle ordering,
queue/fact-marker SQL and HA lifecycle remain unimplemented. No live HA/ARM
benchmark/deploy claim. Planning unchanged; Topology CA4-104 remains later.

### Exact next action

Review/commit record foundation when requested. Continue the generation-bound
producer admission integration using a durable active-composition reference;
record concrete activation/fence/port lifecycle design against L0 §4.7/§5 before
coding. Separate staged value construction from activation, which is the durable
atomic manifest/layer/invalidation transaction followed by all-pointer swap at a
cycle boundary. Never treat a supplied generation id, source kind/owner string or
manifest object as independent proof of authority. Producer staging's resolved
metadata must feed concrete ports without per-fact pattern lookup. Preserve
state/event separation and durable-baseline/live-transition distinctions. Git and
deploy policies remain proposals; no clarification is pending from this slice.


## Active slice — generation-fenced fixed-source state builders

Committed generation contracts as47a4dd4 and pushed new origin/feat/v3-implementation
at developer request, upstream set; local/remote SHA matched. Planningaa4455a now
has CA4-106 link changes in L6/L8/registry/backlog, read-only and outside current
L0/L1 scope. Build staged fixed-source state ports with explicit active-generation
reader and pre/post-construction fence. Plan testing/STATE_PRODUCER_PORTS.md.


## Latest checkpoint — pushed branch and fixed-source state ports, 2026-10-16

At developer request committed generation records as47a4dd4 and pushed with
`git push --set-upstream origin feat/v3-implementation`: new remote branch,
tracking set, local/upstream SHA47a4dd4094e91be178b4aff44a1fc4f0adfa661b matched.
Only previously committed code was pushed; new port work below is uncommitted.
PlanningHEADaa4455a now has uncommitted CA4-106 (L6/L8 notification links plus
registry/backlog/review); read it, no impact on owning L0/L1 contracts. Planning
remained read-only. Read L0 §4/§4.7/§5.1/§5.2 and L2 §2.3/§2.5 for this slice.
Impact/design before code in testing/STATE_PRODUCER_PORTS.md.

Added runtime/state_producers.py: trusted core staging prepares immutable
FixedStateProducerRegistration and factory-only PreparedStateProducerGeneration
against an existing composed static claim. Checks declaration/owner, production
source shape, duplicate registration; owns copied source/claim snapshots and a
read-only lookup map. A staged subset is explicit, not all-producer completeness.
Staging-only bind captures a fixed-source state port and explicit active-snapshot
reader owned by the serialized coordinator. Build rejects before payload access
unless that exact prepared object is installed; checks again before return in case
field access reenters. Equal IDs/record values cannot bypass snapshot identity.

Fact type/place/kind/identity/actor/config/route come from trusted staging; runtime
build accepts value/confidence/availability/evidence plus explicit cycle instant
and correlation only. No UUID default, source override, pattern lookup, I/O or
await. Existing build_house_fact returns FactBuildResult with diagnostics unchanged.
Variable fusion routes, per-edge actor ingress and events are not served by this
fixed-source port. No code here proves source/digest authenticity or durably
activates a snapshot: the real registry/coordinator must supply coherent staged
inputs and expose its installed image only after §4.7 commit + boundary swap.

22 focused,1664 full V3 tests passed(seed3145). Ruff lint/format88files,mypy34sources,
diff pass. Decision/current-generation and boundary/source/diagnostic cases,2 seeded
PBTs; no compound Boolean decision introduced. Local deadline=None for these two
functional PBTs fixes a reproduced Hypothesis timing-only FlakyFailure without
weakening domain assertions or changing global policy. Fresh verified mutmut226:
161killed,65reviewed equivalents(60prose,3temporary optional validation fields,
2discarded staging placeholders), zero errors/timeouts/skipped/untested/interrupted.
Earlier timeout campaigns discarded and restarted. Strengthened UUID test before
staging kills a genuine purity mutant; production source already explicit. All12
semantic supplements killed with clean22-test baseline. No hot-path pattern lookup
fixture passes. Evidence STATE_PRODUCER_PORTS.md/STATE_PRODUCER_PORT_MUTANTS.md.
Default scope28modules, no dependency/new policy/persisted-schema/HA contract change.

New source/tests/supplement/scope/evidence/README/handoff remain uncommitted and
unpushed. No actual acceptance/live index, AppendOrder, queue/fact-marker SQL,
authenticated ingress, event port, generation transaction/controller or HA runtime
wiring. Port result is not a durable receipt or later publication authorization.
No HA/live/ARM benchmark/deploy claim. Git/deploy proposals still pending.

### Exact next action

Review/commit this fixed-source port slice when requested. Continue serialized
coordinator/state acceptance: capture installed generation/cycle context, consume
construction diagnostics, compare against live current index and assign ordered
accepted transitions. Re-read L0 §4.0/§4.1/§4.2/§4.7/§5 before concrete order design.
Keep actual durable activation + all-pointer boundary swap as the coordinator/
configuration writer integration obligation, never infer authority from objects or
ids alone. Fixed-source subset does not replace variable-route/verified-ingress/
event owners. Preserve ordinary state versus forced-durable baseline paths and
use pre-resolved bindings without per-fact patterns. Planning CA4-106 remains
Claude-owned; Topology CA4-104 later. No clarification pending from this slice.


## Active slice — live state acceptance and append order

Committed ports as4cef5a9 at developer request; no new push requested. Planning
 aa4455a unchanged CA4-106 scope, read-only. Implement explicit cycle context,
live current index and ordered state transitions, integrating fixed-source port
and diagnostic sink. Plan recorded in testing/STATE_ACCEPTANCE.md before code.
No buffer/queue/SQL publication integration or event/forced-baseline path yet.


## Latest checkpoint — live current state and coordinator order, 2026-10-16

Committed previous fixed-source producer ports as `4cef5a9` at developer request.
No push this turn; tracking branch remains at `47a4dd4`. Planning remains read-only
at `aa4455a` with Claude's CA4-106 L6/L8/registry/backlog/review changes; no change
to owning L0/L1 requirements. Read L0 §4.0/§4.1/§4.2/§4.7, §3.5 and §5.2.
The pre-implementation impact is recorded in testing/STATE_ACCEPTANCE.md.

New runtime/state_acceptance.py implements the live comparison/order step:
- Immutable cycle context captures installed prepared snapshot, supplied instant
  and explicit correlation. Cycle ids increase from an explicit seed (default 0);
  restoring that seed across restart belongs to the durable coordinator.
- Fixed-source port must belong to the cycle's exact installed snapshot; new
  require_generation checks both captured and installed identities.
- Consume builder diagnostics, compare canonical state fingerprint with O(1)
  current lookup, allocate AppendOrder only on change and update current index.
  Equal-time on/off/on returns three ordered immutable transitions. Time, origin
  and evidence alone do not change current or consume an ordinal.
- AppendOrder is external metadata; HouseFact/Provenance fields are unchanged.
  Shared allocator permits future event ordering, not event admission.
- Reentrancy, closed/old contexts and generation replacement are rejected.
  Construction/diagnostic failure leaves current/order untouched; recheck snapshot
  after callbacks. Failed/stale cycle can close without claiming durable completion.

Each returned transition must be forwarded synchronously to the future buffer/
queue owner before the next admission. This component stores only last current
per key, not a process journal or history. It does not yet implement atomic
buffer+queue publication, forced durable epoch/reseed baselines, retention/overflow,
event admission, observer delivery, generation invalidation or fact-marker SQL.
Installed reader remains a dependency on the future durable activation controller;
no source/digest/SQL authenticity is inferred from a prepared object.

Verification: 61 focused tests (38 coordinator, 23 ports), 1703 full V3 tests pass,
seed 3145; Ruff lint/format 91 files, mypy 35 sources. Decision tables and boundary
cases plus two seeded transition-sequence properties; no compound Boolean
predicate introduced (MC/DC N/A for sequential guards). Mutation details are in
STATE_ACCEPTANCE_MUTANTS.md: fresh 447 generated, 302 killed, 145 reviewed equivalent
survivors, zero errors/timeouts/skips/untested/interrupted; all 14 coordinator and
13 port semantic seeds killed. Functional properties locally disable timing deadlines,
not semantic assertions. No performance/HA/live/crash/deploy evidence claimed.
No dependencies, persisted schema, HA contract or product/Git/deploy policy changed.
New slice/source/tests/evidence/scope/handoff remain uncommitted and unpushed.

### Exact next action

Review/commit the live comparison/order slice if requested. Re-read current L0
§4.1/§4.2, §4.4 and §7 before implementing short-term history + bounded durable queue
publication around returned transitions. Preserve all changes within a cycle and
live current on durable failure; forced durable baselines have a separate path.
Explicitly design publication failure semantics and overflow/recovery integration
before connecting to the real cycle coordinator. Actual activation + all-layer
boundary swap, variable-route/verified actor/event producers and fact-marker SQL
remain obligations, not implied by this slice. No planning edits or clarification
pending; CA4-104 Topology and CA4-106 panels remain later slices.


## Active slice — short-term state transition retention

Committed previous live index/order slice as `816e784`; no push requested.
Build the state-only buffer described in testing/STATE_BUFFER.md, retaining every
accepted transition plus the necessary at-or-before-horizon predecessor. Horizons
are supplied by trusted staging; event buffers, frozen history completeness and
bounded queue/recovery remain separate integrations. No planning edits.


## Latest checkpoint — short-term state transition retention, 2026-10-16

Committed the verified live index/order slice as `816e784` at developer request.
No push this turn: upstream remains `47a4dd4`. Planning remains `aa4455a` with
Claude's CA4-106 edits (L6/L8/registry/backlog/review), read-only. Read current
L0 §4.0–§4.3 and §13 buffer/sparse predecessor acceptance; before-code impact and
five-method evidence are in testing/STATE_BUFFER.md.

Added runtime/state_buffer.py, a state-only retention subcomponent consuming
trusted AcceptedStateTransition outputs. Caller supplies a complete staged key /
maximum-declared-horizon map; horizons are owned snapshots, max(900 s, supplied
Window). No per-append pattern lookup, disk read, serialization or maintenance
scan. Every transition is retained in global append order, including same-cycle
on/off/on. Invalid/repeated/backward positions and inconsistent cycle instants
reject before mutation, including across separate keys. Order/id gaps are valid.

Explicit maintenance takes a non-regressing cycle-clock instant outside evaluation;
future appends cannot predate it. Per-stream deques evict only a superseded record
whose successor is already in effect at the horizon's start, preserving the final
predecessor even if arbitrarily old and keeping latest indefinitely. Shared
canonical-decimal derive_instant determines successor expiration; overflow leaves
it retained. Work is O(streams + removed records), not a scan of all retained facts.
Raw tuple snapshots preserve immutable records after later append/maintenance;
they are not policy reads and do not certify complete observation coverage.

28 focused tests, 1731 full V3 tests pass (seed 3145); Ruff lint/format 94 files,
mypy 36 sources, diff checks pass. Boundary tests include expiry ±1 µs, horizon
900 ±1 µs, fractional 900.0000001 s and unrepresentable expiration, empty/sparse/
same-instant streams and clock/order failures. Decision rows and one seeded PBT
for predecessor + all later transitions, suffix retention/latest/idempotence.
MC/DC N/A (sequential single-condition guards, no compound predicate). Fresh
mutmut 102 generated: 61 killed, 41 reviewed equivalents (40 prose, 1 initial
sentinel), zero errors/timeouts/skips/untested/interrupted. All 8 semantic seeds
killed on clean 28-test baseline; exact diffs/proofs in STATE_BUFFER_MUTANTS.md.
Permanent mutation scope is 30 modules. No new dependency, schema, HA public
contract or product/Git/deploy policy. No live/HA/ARM-throughput/crash claim.

New buffer/source/test/supplement/evidence/config/handoff changes are uncommitted
and unpushed. No event-buffer admission, typed requirement union, atomic horizon
swap/shrink, frozen barrier/source-age completeness, previous-cycle snapshot,
buffer-byte diagnostics, publication to durable queue or fact SQL implemented.
Current-index/order coordinator is unchanged and still requires synchronous
forwarding of its returned transitions to the future buffer+queue owner. Forced
durable recovery baselines must not add duplicate live buffer edges.

### Exact next action

Review/commit this retention slice when requested. Re-read L0 §4.1/§4.2/§4.4/§4.6
before designing the bounded durable queue and publication around live acceptance.
Queue byte accounting must use canonical UTF-8 fact and continuity metadata,
preserve append ordering / retry after disk failure and obey ordinary versus
irreducible global overflow with per-key acknowledged recovery. Do not introduce
an unbounded interim journal or treat queue admission as durable acknowledgement.
Events, typed requirement staging and FrozenHistoryView remain later integrations;
raw buffer snapshots must not be exposed as proof of history completeness.
Planning remains Claude-owned; no new clarification is pending from this slice.


## Active slice — retry queue pure mechanisms

Committed state buffer as `2e51cee` and pushed branch at developer request. Local
HEAD and origin/feat/v3-implementation match. Plan in testing/RETRY_QUEUE_POLICY.md
before implementation: exact budget, canonical fact/order bytes and overflow
priority partition. No live queue admission until loss accounting/recovery and
writer-retry ownership are integrated. Planning read-only, no new product policy.


## Latest checkpoint — retry queue pure mechanisms, 2026-10-16

Committed state buffer as `2e51cee`, signed off, and pushed `feat/v3-implementation`
to origin at developer request. Verified local HEAD and remote tracking ref both
`2e51ceef6f12769da61d1c8418d7909bfc3026f7`; worktree clean before new slice. This
push includes previous local commits `4cef5a9` and `816e784`. Planning remained
read-only at `aa4455a` with Claude's CA4-106 L6/L8/navigation edits; owning L0 is
unchanged. Read L0 §4.0/§4.1/§4.2/§4.4/§4.6/§9/§10/§13. Before-code impact in
testing/RETRY_QUEUE_POLICY.md.

Added runtime/retry_queue_policy.py with pure helpers for the future queue:
- retry_queue_budget accepts normalized positive enforceable memory-limit bytes
  or None. Capacity is max(32 MiB, limit/20), floored only to indivisible bytes;
  source records floor or memory_limit using the exact rational comparison.
  No probe, ambient resource lookup or implicit mutable budget. Future health
  owner invokes this only on snapshot publication; reduction alone discards nothing.
- queued_fact_bytes serializes the complete immutable HouseFact and AppendOrder
  envelope for exact UTF-8 accounting. It neither admits nor authorizes a fact,
  and is an internal queue representation, not SQL schema or HouseFact fields.
  Future queue must additionally count continuity/loss metadata/reserved marker.
- RetryEvictionCandidate describes transient index metadata. Priority partition
  returns order references: superseded state entries FIFO, events FIFO, then a
  separate protected tier (latest state per WHAT+WHERE plus continuity boundaries)
  FIFO. No event payload equality/deduplication. Only global overflow may consume
  the protected tier, with loss declaration/invalidation supplied by its owner.
  Duplicate/backward positions and invalid kinds/keys rejected. Linear partition
  is a pure calculation, not required implementation of HA admission or a hardware
  timing claim; concrete queue may maintain indexes incrementally.

44 focused / 1775 full V3 tests pass, seed 3145. Ruff lint/format 97 files, mypy
37 sources, diff checks pass. Decision tables for exact budget source/capacity and
state/event/boundary classification; byte/order/key boundaries. Three seeded
properties: exact Fraction capacity, exhaustive FIFO partition preserving latest
states/event multiplicity, canonical Unicode full-fact round trips. No compound
Boolean decision (MC/DC N/A). Fresh mutmut 141: 93 killed, 48 reviewed generic-prose
equivalents; zero errors/timeouts/skips/untested/interrupted. All 14 semantic seeds
killed on clean 44-test baseline; exact diffs in RETRY_QUEUE_POLICY_MUTANTS.md.
Permanent scope 31 modules. Initial focused fixture erroneously fed an already-
frozen payload back to the input builder; corrected the test's input to declared
JSON-compatible data. No production defect or spec contradiction was found.

New source/tests/supplement/config/evidence/handoff remain uncommitted and unpushed.
No new dependency, public HA contract, durable schema, or product/Git/deploy policy.
No operational queue, loss/gap marker storage, byte-reserve enforcement, in-flight
batch reconciliation, receipt, global invalidation, re-seed/closure or fact SQL
implemented. Existing acceptance/current index and short-term buffer unchanged;
they are not yet wired together with a durable queue. No live/HA/crash/performance
verification claimed.

### Exact next action

Review/commit the queue-helper slice if requested. Re-read current L0 §4.2/§4.4/
§4.6 before building the bounded queue container. Define concrete canonical loss
metadata/global marker representation and account its reserved bytes before
ordinary eviction; preserve stable in-flight batch identity so late receipts
cannot resurrect dropped baselines or advance an invalid watermark. Use tier
indexes if needed for slow hardware; no full scan on every ordinary append.
A failed batch retains order for retry, and global invalidation/recovery needs
fresh per-key producer assertions plus matched durable receipts. Do not connect
ordinary live acceptance to an unbounded or overflow-incomplete interim queue.
Planning is Claude-owned; no new clarification pending from these pure helpers.


## Active slice — bounded pending facts / writer prefix handoff

Committed retry policy helpers as `7c5eec0`; no push requested. Planning read-only
`aa4455a` now includes CA4-107 untracked review (L8 suggestions, no L0 impact).
Before-code plan in testing/PENDING_FACTS.md. Build bounded pending fact storage,
explicit capacity-exhaustion signal and one identity-fenced writer prefix. Keep
live acceptance unwired until loss/global overflow accounting is implemented.


## Latest checkpoint — bounded pending facts / writer prefix, 2026-10-16

Committed verified retry policy helpers as `7c5eec0` at developer request; no push.
Upstream remains `2e51cee`. Planning remains read-only at `aa4455a`, with Claude's
CA4-106 and new CA4-107 review/navigation/L6/L8 work (configuration suggestions);
no owning L0 change. Read L0 §4.0/§4.1/§4.2/§4.4/§4.6 and existing transaction
writer: SQLiteTransactionWriter.run returns only after COMMIT. Before-code plan
and five-method evidence in testing/PENDING_FACTS.md.

New runtime/pending_facts.py:
- prepare_pending_fact takes a trusted admitted HouseFact, assigned AppendOrder
  and explicit state/event kind. Reuses queued_fact_bytes and RetryEvictionCandidate;
  only state extracts FactIdentityKey. Prepared immutable canonical bytes are shared
  across retries; no event payload deduplication, source/generation authority granted.
- BoundedPendingFacts holds an ordered dictionary and exact queued-byte counter.
  Capacity and reserved metadata bytes are explicit dependencies; production owner
  derives capacity from published retry budget. Tiny test capacities are mechanism
  fixtures, not new operational defaults. A failed capacity check returns False,
  retains no input and consumes no position. This is not product admission policy.
- Published lower capacity discards nothing. Successful append requires strictly
  increasing order and coherent cycle instant; only order/instant metadata survive
  retirement, not a historical payload journal. Ordinary append does no scan or I/O.
- One immutable prefix lease at a time, ending at an existing order. In-flight
  data remain queued/counted; later appends remain after prefix acknowledgement.
  Failure releases lease only; a retry creates another identity. Equal-valued old,
  foreign and completed leases cannot remove pending work. Encoded bytes/facts are
  not copied or serialized again during handoff/retry.
- acknowledge is trusted-host bookkeeping after durable success, not proof derived
  from a constructed lease. Host must return to serialized coordinator after writer
  COMMIT. No worker mutates the container. Lease end is not a full-cycle certificate.

34 focused / 1809 full V3 tests pass (seed 3145); Ruff lint/format 100 files, mypy
38 sources, diff checks pass. Capacity/reserve/lease decision tables; ±1 byte and
cycle/order/prefix boundaries. One seeded generated append/ack/retry/resize sequence
preserves exact pending bytes/order/multiplicity. MC/DC N/A: sequential single-
condition guards. Fresh mutmut 199: 130 killed, 69 reviewed equivalent error-detail
changes (68 prose, 1 KeyError argument); zero errors/timeouts/skips/untested/
interrupted. All 13 semantic supplements killed with clean 34-test baseline;
exact diffs/proofs in PENDING_FACT_MUTANTS.md. Permanent scope 32 modules.
Initial fixture assumed two differently sized payloads fit the smaller capacity;
fixed fixture capacity, production unchanged. No implementation bug/spec conflict
found. No dependencies, HA public contract, SQL schema or product/Git/deploy policy.

New source/tests/supplement/config/evidence/handoff remain uncommitted and unpushed.
No automatic discard API, continuity/loss/global marker representation or reserve
sizing, overflow controller, baseline invalidation/recovery/closure, family-specific
append-once checks, completed-cycle grouping/marker SQL, asynchronous writer host,
receipt proof or HA integration added. Container is not connected to live acceptance;
False must be handled by the future overflow owner before that integration.
No HA/crash/disk/performance claim. The short-term/current components are unchanged.

### Exact next action

Review/commit pending-fact slice if requested. Read current L0 §4.4/§4.6 before
implementing canonical stream/global loss metadata and reserve sizing, then the
bounded overflow controller. Explicitly resolve lifetime/accounting of an in-flight
writer prefix when new losses are declared; its stable attempt identity and late
receipt must not certify discarded baselines or an obsolete continuity boundary.
Only after this controller handles oversized/new/protected items and all metadata
bytes should live state acceptance publish to buffer + queue. Cycle end must
atomically persist facts plus CycleCommitMarker; trusted host acknowledges only
after COMMIT. Do not silently map capacity failure to loss or queue acceptance to
recovery. Planning remains Claude-owned, no new clarification pending in this slice.


## Active slice — bounded canonical queue loss markers

Committed pending facts as `d848c1f`; no push. Plan in testing/QUEUE_LOSS.md before
code. Implement stream loss merging and global historical/invalidation boundaries,
with canonical bounded projections and explicit staged stream refs. Overflow
controller and in-flight eviction remain dependent work; no live integration.


## Latest checkpoint — canonical queue loss markers, 2026-10-16

Committed bounded pending facts as `d848c1f` at developer request; no push.
Upstream remains `2e51cee`. Planning `aa4455a` read-only, unchanged dirty CA4-106/
107 L6/L8/navigation scope. Read L0 §4.0/§4.1/§4.4/§4.6/§10/§13 and L1 §3
PersistedProjection. Before-code impact in testing/QUEUE_LOSS.md.

New runtime/queue_loss.py implements bounded value mechanics:
- LossStreamBinding is immutable staging metadata mapping a supplied stable
  stream_ref to kind/WHAT/WHERE; owns a base Location snapshot. Ref is an internal
  metadata indirection, not a new fact identity or authority token. Staging table
  validation requires a bijection; equivalent duplicates are harmless, aliases /
  reused refs for another stream rejected. State/event stream kinds stay distinct.
- Flat stream marker projection references that id, avoiding a copy of arbitrarily
  long Location identifiers into 8 KiB runtime metadata. Staging proves the ref fits
  a full-shape marker using canonical instant lengths. Future owner must persist
  and preserve mappings across generations/restarts before/with referencing markers;
  neither allocation nor persistence/lookup is implemented here.
- fact_queue_loss validates the pre-resolved kind and WHAT/WHERE without patterns,
  keeps only discarded when, and retains no fact values/evidence/provenance in the
  marker. merge_stream_losses keeps one earliest/latest extent for that ref.
- GlobalQueueLoss keeps first/latest historical loss separate from invalidated_at
  and AppendOrder. Opening folds replaced stream markers, including earlier starts.
  Ordinary extension leaves invalidation unchanged; explicit advancement enforces
  coherent non-regressing cycle/order boundaries, with same-boundary idempotence.
  last_lost_at never closes the epoch or acknowledges a baseline.
- Projections use existing immutable depth-two / 8 KiB / numeric validation.
  GLOBAL_LOSS_RESERVE_BYTES reuses MAX_PAYLOAD_BYTES (8 KiB), not a new operational
  quota. Actual global bytes draw from that reserve, not an additional double charge.
  Ordinary stream markers count additionally until replaced by the global marker.

55 focused / 1864 full V3 tests pass (seed3145); Ruff lint/format103 files, mypy39
sources, diff checks pass. Decision tables and byte/time/order/location boundaries;
MC/DC for both existing-and-incompatible mapping checks (new F/T→False, duplicate
T/F→False, conflict T/T→True), full pairs in QUEUE_LOSS.md. Two seeded merge/extent/
invalidation properties. Fresh mutmut335:215killed,120reviewed generic-prose
equivalents; zero errors/timeouts/skips/untested/interrupted. All14 semantic
supplements killed on clean55-test baseline; exact diffs in QUEUE_LOSS_MUTANTS.md.
Normal scope33modules. Initial review found test gaps for zone_id preservation and
global opening with loss exactly at detection; added these plus distinct-room
binding cases. Correct production behavior unchanged. No dependency/SQL schema/
HA public contract/product/Git/deploy policy change or hardware/HA/crash claim.

New source/tests/supplement/config/evidence/handoff are uncommitted and unpushed.
No discard application, marker container, durable ref map, reserve deployment,
in-flight lease eviction reconciliation, validity receipts, per-key baseline
recovery, global closure, cycle marker SQL or HA publication integrated. Existing
pending storage/live current/short-term buffer unchanged and not wired together.

### Exact next action

Review/commit marker slice if requested. Re-read current L0 §4.2/§4.4/§4.6, then
implement the bounded overflow controller applying retry_eviction_priority with
these canonical marker bytes, staged refs and fixed reserve. Define how its marker
state and in-flight writer prefix are accounted and reconciled before adding any
discard API; a late receipt must not validate a superseded invalidation generation
or obsolete continuity boundary. Persist/ref-resolve bindings before acknowledging
loss metadata. Never map capacity False to undeclared loss. Connect live admission
only when ordinary and irreducible overflow, oversized items and all metadata are
handled; use no second payload journal or full recovery snapshot. Queue admission
and marker construction never recover a key. Planning remains Claude-owned;
no new clarification pending from these value helpers.


## Checkpoint — overflow admission decision, 2026-10-16

Previous marker/instruction block committed as `7aa70ac`. This code, tests and
handoff are committed together under the standing automatic-commit instruction;
use Git for the resulting hash. No push, planning edits or deploy.

Implemented `runtime/overflow_admission.py`: immutable queue index, real prepared-
fact bridge, complete pure admission plan with canonical marker accounting and
one fixed reserve. Covers superseded-state/event FIFO, irreducible protected loss,
metadata collapse, oversized incoming records and independent history/invalidation
advancement. Returns order references, not a second payload journal. No production
callers yet; existing pending-fact storage/leases remain unchanged.

Five-method evidence and exact commands: `testing/OVERFLOW_ADMISSION.md` and
`testing/OVERFLOW_ADMISSION_MUTANTS.md`. Full suite and tool results recorded there.
No new dependency, SQL schema, HA public contract or product rule. No new spec
clarification found. Planning HEAD `aa4455a`, Claude's CA4-106/107 L6/L8/navigation
changes remain untouched.

### Exact next action

Re-read current L0 §4.2/§4.4/§4.6 and inspect pending_facts/queue_loss/overflow_admission
before designing version-fenced live application. Define snapshot identity,
in-flight payload lifetime/accounting, dropped-order reconciliation and stale
receipt handling before adding a discard API. Wire admission only when the
complete ordinary/global path and metadata accounting are supported; capacity
False is not a declared loss. Persist/ref-resolve staged bindings before durable
acknowledgement. Queue plans/markers never validate disk current, advance a durable
watermark or prove recovery. Per-key baseline proof, global closure, atomic cycle
marker SQL and HA integration remain future work. Commit each verified block.

## Checkpoint — pending snapshot fences, 2026-10-16

Previous block `74e7d08`. This verified block is committed automatically with its
handoff. Added factory-only frozen/slotted PendingFactSnapshot, sharing original
prepared facts and active lease identity. Captures exact bytes/capacity/reserve and
last accepted high-water even after drain. require_snapshot checks the opaque
per-container revision token. Every successful append/budget publication/lease/
retry/acknowledgement rotates it; reads, capacity False and rejected operations do
not. No per-append scan: snapshot O(n) on demand, freshness and rotation O(1).

Evidence: testing/PENDING_FENCES.md and PENDING_FENCES_MUTANTS.md; full suite,
Ruff/format/mypy and old/new semantic mutation seeds verified. Existing mutation
runner selectors updated for inserted revision rotations; baseline semantics and
source behavior unchanged. No SQL/HA/dependency/product contract change.

Planning `aa4455a` remains read-only, including Claude's CA4-106/107 changes and
untracked CA4-108 review. No push or deploy. Post-commit critical review completed: no defect found in the bounded API.
See testing/PENDING_FENCES_REVIEW.md for the combined-sequence result and limits.

### Exact next action

Build joint admission ownership over pending snapshot plus marker state and ref
bindings, then define the lifetime/accounting of evicted records still referenced
by a worker before implementing atomic application. Snapshot validation alone is
not a complete overflow controller: callers must not yield between validation and
mutation, and separate marker/global state needs the same joint revision fence.
There is still no discard API and live overflow remains unwired. Do not treat an
in-memory lease/snapshot as a durability receipt or a per-key recovery proof.
Persist staged refs, loss boundaries, invalidation and full-cycle markers with
proper acknowledgement ordering before live integration. Keep five-method tests
and commit every completed verified block. No new spec clarification identified.

## Checkpoint — joint fact retry ownership, 2026-10-16

Parent `b8374a1`. Added FactRetryQueue over the existing one-payload pending store.
Finite staged bindings, ordinary O(1) append, pressure-time pure plan applied in
one serialized call, exact marker reserve/global collapse, consumed discarded
high-water, one shared worker attempt and identity-based marker reconciliation.
No exposed prepare/apply gap: marker state cannot change between selection and
application. Internal primitive validates snapshot/order/retention/bytes before
mutation, preserving all prior snapshot rejection guarantees.

Pending acknowledgement now removes only surviving leased records. Retry does not
resurrect discarded work. Stream marker growth stays pending after an older ack;
global ack cleans its exact version without clearing the open epoch or validating
any key. Metadata reserve is updated after marker acknowledgement. Prefix lookup
stops at the requested boundary, without allocating the whole queue index.

The logical §4.6 queue byte budget is enforced at admission. One active lease may
still reference discarded payload objects until worker completion; their canonical
bytes are separately visible as detached_in_flight_bytes. No copies/second journal,
no claim those objects were physically freed, no new worker before settlement.
Host must release completed attempts/views. Resident memory is not proved capped
by the logical byte budget. No RSS or hardware throughput benchmark claimed.

Evidence: testing/FACT_RETRY_QUEUE.md and FACT_RETRY_QUEUE_MUTANTS.md. Corrected
a newly introduced numeric-sentinel error only after reproducing failure for a
valid cycle -2; retained order validation now uses an explicit absent predecessor.
Updated pre-existing semantic mutation targets where implementation changed;
their intended faults and baseline assertions are preserved.

Planning HEAD `aa4455a` remains read-only. Claude's current dirty changes include
CA4-106..109, L0 §10.1/§13 health occurrences, L6/L8/architecture/registry/backlog.
CA4-109 does not change queue semantics; health occurrence implementation is future.
No V2 migration, dependency change, push, deploy or public HA/schema change.
This verified code/tests/evidence/handoff block is committed automatically.

### Exact next action

Implement full per-cycle persistence and continuity/audit boundary ownership before
connecting this fact container to live state acceptance. Durable stream-ref mapping
must precede or accompany markers; retain full-cycle marker atomicity and order loss
metadata before/with retained records. Add host diagnostics (including discarded
counts), one dedicated writer dispatch/settlement, baseline validity fencing,
progressive fair re-seed and closure accounting; do not use a queue attempt as
proof of durable baseline/coverage. Adapt boundary/audit ownership to the same
budget rather than wiring a fact-only path prematurely. Respect logical versus
pinned worker memory accounting. Read current planning dependencies first; then
complete a bounded slice, verify all five techniques and commit automatically.

## Checkpoint — CA4-109 pre-code review, 2026-10-16

Read supplied CA4-109 prompt and current planning e170995 (clean), AGENTS/workflow/
registry, L0 §10.1/§13 and relevant §4.1/4.4/4.5/4.7, CA4-109 review/backlog,
L6 §4.3/§11 and L8 §10.3 context. Reviewed transaction writer, fact retry queue,
pending facts, planner/loss values, continuity accounting, generation records and
producer fences. No authoritative persistence-error owner or composed manifest
activation implementation exists. Proposed coordinator owner:
`runtime/persistence_health.py` fed by actual host write outcomes; not implemented.
Resource RuntimeHealthSnapshot references are correct, no naming fix needed.
Overflow/gap diagnostics must remain independent degradation.

Stopped before runtime code per the supplied prompt's ambiguity rule:

1. L0 §10.1/§13 and L6 §11 do not select the exact successful operation that clears
   persistence_write_failing (real write vs empty/read-only commit, connection
   recreation, failed work retry vs another write). Do not invent this criterion.
2. The §10.1 operation_id formula collides for repeated causes_changed to the same
   cause set within one still-open episode. This contradicts per-transition
   occurrences and outbox uniqueness §4.5/L6 §4.3. Exact formula reproducer confirmed
   transitions 2 and 4 have identical IDs. No tracker code used/added.

Prompt, review, scenarios and reproduction evidence:
`clarifications/RUNTIME_HEALTH_CA4109.md`. Planning untouched. Only documentation
changed, uncommitted; no completed code block in this stopped review. Follow the
supplied task's no-commit instruction. No new gates run; last code evidence still
1988 tests at 7c77c49. No Layer 6/8 code, schema or HA change.

### Exact next action

Give Claude RUNTIME_HEALTH_CA4109.md and wait for normative clarification/commit.
Then re-read current owning/dependent sections, implement health contract/tracker
and agreed actual-write outcome ownership with five-method evidence. Keep manifest
activation an explicit tested input until its real owner exists. Do not infer
health from retry calls, overflow, backlog or incomplete observation. The prior
queue/cycle persistence next steps remain valid after this directed CA4-109 task.

## Checkpoint — CA4-109/110 runtime health, 2026-10-16

Planning 907fdf2 is clean and read-only; both blockers in RUNTIME_HEALTH_CA4109.md
resolved and marked historical. Runtime error causes remain closed and separate
from resource telemetry, overflow/gaps and degradation diagnostics.

Added contracts/runtime_health.py: immutable RuntimeHealthOccurrence with canonical
nonempty causes, transition_sequence, exact SHA-256 domain/[run_id, sequence] ID,
EvidenceInstant validation, canonical builder and read-only consumer Protocol.
RuntimeHealthTracker owns one run's transition count/current causes/latest occurrence;
identical input emits nothing, restored carries last causes, return to old causes
gets a new ID. A consumer retains the original immutable occurrence for exact retry;
only the latest is kept by tracker (no delivery journal). Host supplies fresh run_id.

Added runtime/persistence_health.py: one authoritative persistence failure owner,
finite injected write-kind inventory, typed DurableWriteOutcome(kind,outcome,retained)
and None for explicit non-outcomes. Uncertainty counts as failure. Actual commits
clear the latest-failure flag and that kind; release removes only retained failed
work. No inference from queue.retry, backlog, overflow or lost observation proof.
The two-condition OR has MC/DC evidence; source is payload-free and has no I/O.

No authoritative composed activation or shared persistence dispatch/settlement host
exists yet. no_active_manifest remains an explicit tested bool. Write outcomes
and retained-work releases are tested directly; future host must classify actual
mutating transactions (including needed setup), order settlements once and sample
tracker after changes. SQL primitive unchanged; no Layer6/8 implementation. Consumers
will receive occurrences outside cycles; causes_changed is audit only in Layer6.

Evidence and commands: testing/RUNTIME_HEALTH.md and RUNTIME_HEALTH_MUTANTS.md.
Prior uncommitted review/handoff incorporated as relevant history, not overwritten.
No new dependency, schema/HA public contract change, planning edit, push or deploy.
The developer's standing automatic-commit instruction authorizes this verified block;
source/tests/evidence and handoff are committed together without requesting it again.

### Exact next action

Continue full-cycle persistence/continuity-audit ownership and the common dedicated
writer host from the fact-queue checkpoint. At host integration, report only actual
durable-write outcomes (not reads, bare setup, empty commits or closed refusals),
release failed-kind state when its owner ceases retention, then observe health with
actual manifest activation state. Deliver returned occurrences read-only outside
cycles; do not expose them to resolvers/policies/ApplyStep. Persist source refs,
loss/invalidation metadata and full-cycle markers atomically and fence baseline
validity/recovery before connecting fact admission to HA. No additional CA4-110
clarification remains. Keep all five test techniques and automatic verified commits.

## Checkpoint — atomic cycle facts and marker SQL, 2026-10-16

Parent e63e59f; planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty). Added the exact two-field
CycleCommitMarker with canonical EvidenceInstant/primitive integer/bounded flat
projection validation. Added sqlite_cycle_batch schema staging and composable
CycleFactBatchWrite, sharing prepared immutable facts (no payload re-encoding).

Versioned internal tables store full inline canonical fact/order bytes plus kind
by explicit run/cycle/ordinal namespace, and marker by run/cycle. SQL parameters
bind namespace as data. Every batch validates same cycle, strictly increasing
ordinals and one fact instant; gaps in ordinals may reflect already accounted loss.
completed_at is passed explicitly, not silently equated with the fact instant.

New cycle rows and marker commit together through SQLiteTransactionWriter.run;
SQL operation neither commits nor acknowledges the queue. Empty cycle writes its
marker. Exact entire-batch replay returns inserted=False; altered completion time,
fact bytes/kind/count, or existing unmarked rows reject without mutation. Candidate
result is publishable only after COMMIT. inserted describes only this operation;
composed transactions may separately mutate metadata and health host must account
for that. No health outcome is reported from inside SQL or inferred from a replay.

Evidence: testing/SQLITE_CYCLE_BATCH.md and SQLITE_CYCLE_BATCH_MUTANTS.md, real
on-disk SQLite/WAL/FULL, before-marker and pre-COMMIT rollback, reopen, exact retry,
namespace collision isolation, clock-gap composition, generated transaction cases
and five-technique review. No production bug fix; mutation review strengthened
exact projection keys and envelope boundaries. No dependency/HA contract change,
V2 migration, planning edit, push or deployment. Source/evidence/handoff committed
under the standing developer instruction.

### Exact next action

Implement coordinator full-cycle sealing and complete transaction composition:
accepted state/event and audit facts plus continuity/loss declarations, run namespace
and full end boundary. This SQL tuple alone cannot prove a complete sealed cycle;
never publish a marker using just the intake max ordinal or a partial queue prefix.
Add durable latest-value index/query/retention/decoding, stable source-ref mapping,
loss/global-invalidation storage and baseline validity fencing before live writes.
Build one dedicated writer host, dispatch bounded immutable refs, release/ack only
after actual COMMIT, classify actual-write outcomes for PersistenceHealth/health
tracker outside cycles and preserve strict receipt identity/order. Read/no-op
commits/closed refusals are not health recovery; per-cycle marker success alone
never proves observation continuity, global closure or a valid recovered key.
Clean-shutdown single-use marker/bootstrap hydration remain future. Keep five-method
verification and automatic commits; push/deploy remain separately authorized.

## Checkpoint — final cycle append boundary, 2026-10-16

Parent f1f561e; planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty), no spec changes. Added the exact
CycleInputBarrier shape with primitive/canonical/flat projection validation.
StateAcceptanceCoordinator remains the sole fact/event append-order allocator.
capture_input_barrier freezes it once after intake and returns the same object on
repeated calls, even after later state/event appends. complete_cycle requires that
capture and the current cycle/generation, validates final metadata, closes allocation
and returns factory-only frozen CompletedCycleBoundary with the original intake
and final ordinal. Both normal and abort closes clear intake for the next cycle;
end_cycle still returns no certificate and permits cleanup after generation failure.
No payload history or completion journal added; capture/seal are O(1) metadata work.

Added compose_loss_free_cycle to existing SQL module: only full completion shape,
exact ordinals 1..final with same cycle/instant and original prepared tuple qualify.
Intake-only objects, omitted late facts/audits, shifted/gapped tuples or allocated
but unforwarded reservations reject before SQL. completed_at remains caller input.
Composition uses O(n) in provided refs, no huge range/set allocation or new payload
copy; storage operation/schema semantics from f1f561e unchanged.

This seals allocator positions when trusted phase owner declares evaluation done;
it cannot prove correct phase scheduling, original payload authority/forwarding,
fresh complete HA intake, external audit/continuity inventory, acknowledged loss,
watermark/baseline recovery, global closure or clean shutdown. The loss-free path
must not waive a missing ordinal. Context must not confuse full fact ordinal with
the separate ContinuityAccountingBarrier sequence for all durability obligations.

Evidence: testing/CYCLE_SEAL.md and CYCLE_SEAL_MUTANTS.md. Full/targeted suites,
Ruff/format/mypy, real SQL cycle composition and old/new semantic mutations verified.
Initial fixture omitted the event correlation_id; corrected fixture before the
green mutation baseline. No production bug fix or new product choice. Existing
mutation source selector for end_cycle narrowed after adding a second normal close;
the intended old lifecycle defect is unchanged. No dependency/HA/schema changes,
planning edits, push or deploy. Verified code/evidence/handoff committed automatically.

### Exact next action

Pair completed full append boundaries with a complete continuity accounting inventory
(all accepted facts plus independently queued audits and continuity metadata). Add
durable source-ref/loss/global-invalidation storage and matched transaction receipts
before supporting gapped-cycle composition. Never infer written from discarded or
from intake-only max ordinal. Add common dedicated writer dispatch/settlement and
latest-value validity/query/retention ownership before live queue/HA wiring. Report
actual mutating-write outcomes to PersistenceHealth and health tracker outside
cycles; keep no-op/read/closed-refusal exclusions. Completion is not a durable
receipt or fresh HA barrier. Clean shutdown/hydration/re-seed/closure remain future.
Read current specs/dependencies and verify/commit each bounded block automatically.

## Checkpoint — critical persistence review, 2026-10-16

Reviewed e1c6de4 and recent queue/health/atomic-cycle/sealing commits against clean
read-only planning 907fdf2. One confirmed P1: synchronous overflow admission rebuilds
all queued metadata and serializes loss markers twice per pending fact. At the real
32 MiB budget, 79,144 tiny events produce ~2.87 seconds per new overflowing admission
on this native arm64 host. Deterministic 5,000-record probe: 10,008 marker projections
for one admission. See testing/CRITICAL_REVIEW_20261016_PERSISTENCE.md for source
locations, reproduction, evidence, scope and limitations. No other confirmed
functional defect found in the reviewed primitives; missing shared host/recovery
integration remains pending, not completed by these commits.

Full suite rerun: 2,130 passed (11.04 s), with Hypothesis in-memory-db fallback
warnings under sandbox. Ruff lint/format (123 files) and mypy (47 sources) passed.
No source/test edits or fresh mutation campaign; no HA/Pi benchmark, planning edit,
push or deploy. Review/handoff documentation is uncommitted; code remains e1c6de4.

### Exact next action

Fix P1 overflow CPU cost before live coordinator/HA wiring. First add a failing
structural regression, preserve staged validation/loss/priority/lease identity,
reduce per-admission queue-wide reconstruction and marker serialization, and repeat
full-budget pressure measurements plus five-method verification. Do not assume
removing duplicate serialization alone resolves the repeated full scans. Continue
independent durable accounting/host/validity work after this gate. No new spec or
numerical latency policy was approved by the review. Commit each completed verified
code block under standing authorization.

## Checkpoint — approved incremental overflow indexes, 2026-10-16

Developer approved the metadata-memory tradeoff. Parent e1c6de4, planning HEAD 907fdf2
read-only (final CA4-111 UI/accessibility edits dirty). Added eviction_index.py (latest-state refs, event ordered set, indexed
superseded min-heap); updated pending_facts.py (ordered storage and validated delta)
and fact_retry_queue.py (lazy priority planning, eager index cleanup on drop/ack).
overflow_admission.py now shares one policy engine between indexed owner and the
existing fully validated snapshot wrapper. Changed stream ranges/global extent
are accumulated locally and serialized at completion; no hypothetical marker per
retained fact. No additional payload journal, worker or dependency.

Three regressions failed before the fix as expected. Added incremental properties,
exact-fit event/legacy retention/zero-reserve/revision/heap/drain tests and bulk
marker-serialization checks. Preserved FIFO priorities, protected-state/global
fallback, loss ranges/invalidation, marker version identity, high-water fencing and
single active writer lifetime. Public queue/lease semantics are unchanged. Updated
old semantic mutation selectors for refactored code, not their intended defects.
Permanent mutmut scope adds the new index; benchmark script is explicit local use.

Evidence: testing/INCREMENTAL_OVERFLOW.md and INCREMENTAL_OVERFLOW_MUTANTS.md.
Final gates repeated in actual implementation worktree: 2,156 V3 tests pass
(15.53 s, seed3145), Ruff lint/format (127 files) and mypy (48 sources) pass.
Hypothesis storage was redirected to /private/tmp; no database-fallback warnings. Final mutmut: 1,276/979 killed/297 inspected equivalents,
no timeouts/errors. Supplementary seeds 13+15+4 killed. 10,000 differential admissions
match pre-fix planner (seed41046). 32 MiB/79,144 events: steady pressure median
0.0313 ms vs previous 2,871.87 ms. This is native arm64 local evidence, not Pi/HA.

A real-sized 64 MiB -> 32 MiB budget reduction still discards 79,166 records in
~307 ms (indicative measurement). Synthetic reserve-only collapse: ~237 ms. The
repeated full-queue reconstruction defect is corrected; synchronous mass eviction
and object reclamation remain open latency concerns. Do not claim complete §4.6
responsiveness or slow-hardware certification. No numerical time budget approved.
Review docs from the preceding turn are included with this verified code block.
No planning/V2 edits, public HA/schema change, push or deploy. Automatic signed
commit follows verification; use Git for hash and actual status on resumption.

### Exact next action

Resolve mass-eviction/reclamation latency under large new items and budget shrink,
preserving the same approved drop order, exact loss and byte accounting, bounded
metadata, active-lease safety and serialized ownership. Present any needed product
choice before changing semantics. No live queue/HA wiring until this concern is
resolved. Common writer host, independent audit/continuity/loss durability inventory,
latest-value validity and recovery remain the subsequent integration work.

## Decision — defer further mass-eviction optimization, 2026-10-16

Developer explicitly agreed to keep the current implementation at 5639c41. The
repeated saturation defect is corrected. Destructive budget shrink/mass removal
is expected to be uncommon; extra implementation complexity is not justified by
the present local ~307 ms measurement. Treat it as a known limitation, not a gate
blocking subsequent development/integration. This supersedes the preceding exact
next action and the earlier requirement to resolve it before live HA wiring.

During future HA and slower-hardware integration tests, measure duration and
frequency, including repeated budget oscillations. Revisit optimization only if
operational delays are observed. Do not infer a Raspberry Pi bound, a one-time
frequency guarantee, a new numerical latency threshold or complete §4.6 compliance
from this decision. Eviction priorities, budget and loss/durability guarantees
remain authoritative and unchanged. No chunked processing/concurrency/new structures
are approved or needed now.

Documentation-only update to WORKING_CONTEXT, RESUME_PROMPT and review/evidence
notes. No source or test change; diff check only this turn, no runtime/mutation
rerun. Prior 2,156-test and tooling/mutation evidence belongs to 5639c41. No planning
edit, push or deployment.

### Exact next action

Resume the bounded persistence integration work: pair full-cycle append seals with
independent audit/continuity/loss accounting, define durable source-ref/loss storage
and matched writer receipts. Proceed toward the common writer host and durable
latest-value validity/recovery before live wiring. Carry the accepted mass-eviction
limitation into future integration measurements; do not reopen optimization without
new evidence or developer instruction.

## Current task — accounted continuity watermark SQL, 2026-10-16

Parent 86f3542; planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty). Implement a bounded prerequisite
for persistence integration: singleton canonical observed-at watermark SQL and pure
composition through the existing complete-prefix accounting gate (L0 §4.4, stored
projection §4.1, ordinary writer §4.2). Explicit end barrier/ranges come from the
future trusted owner. Preserve conservative gaps, no-op health exclusions, and
single serialized SQLiteTransactionWriter COMMIT publication. No independent receipt
inventory, global closure, baseline recovery or live recurrence wiring is inferred.
Expected files: storage/sqlite_continuity_watermark.py, real SQL tests, mutation
supplement/evidence/config and handoff. Tests must cover complete/unknown/unresolved
inventory, empty periods, independent audit holes, monotonicity, replay and rollback.

## Checkpoint — accounted continuity watermark SQL, 2026-10-16

Parent 86f3542, planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty). Added
storage/sqlite_continuity_watermark.py: explicit-transaction singleton schema,
frozen write/result, monotonic canonical observation update, exact no-op replay,
corrupt-storage rejection, and compose_accounted_watermark via existing complete
prefix gate. No accounting sequence is persisted as cross-run proof. Reused the
WAL/FULL writer; result publication waits for COMMIT. advanced concerns only this
operation, not other writes in a composed transaction or health recovery.

New on-disk tests cover inventory/outcome/audit-hole/producer-blocker tables, empty
period, watermark±1 µs, malformed metadata, rollback with cycle facts/marker,
uncertain successful COMMIT/reopen/replay, one-slot schema and generated monotonic
maximum property. Review found a new uncommitted-code barrier re-read bug: its
regression failed before capturing one owned barrier for both gate and write.
No prior production bug or new product policy claimed.

Evidence: testing/SQLITE_CONTINUITY_WATERMARK.md and its mutant review. Final mirror
suite 2,198 passed (seed3145). Final actual-worktree suite: 2,198 passed in
15.29 s, no Hypothesis fallback warnings (storage in /private/tmp). Ruff lint/format
130 files, mypy 49 sources and diff check pass in the actual worktree.
Mutmut 72/52 killed/20 reviewed equivalents, no timeout/error; 9 supplementary
semantic/decorator/schema seeds killed, clean baseline. Permanent scope adds new
module. No planning/HA/dependency/V2 change, live tests, push or deployment. The
accepted mass-eviction limitation remains deferred. Commit verified block with
its evidence and handoff under standing developer authorization.

### Exact next action

Build matched common writer dispatch/settlement and complete accounting inventory
covering accepted facts plus independent audit/continuity/loss obligations. Existing
watermark composer trusts that explicit evidence and cannot issue its own receipts.
Add durable source-ref/loss/global-invalidation storage and latest-value validity/
recovery before live HA wiring. Use one existing system 60-second recurrence for
watermark/clock checks when integrated; no new timer or probe policy. A watermark
never closes a global epoch, heals loss coverage or recovers an unseeded baseline.

## Current task — single writer host and matched settlement, 2026-10-16

Parent 5397c0c; planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty). Build one dedicated thread over the
existing SQLiteTransactionWriter and one active request, no executor backlog/payload
queue. Immutable typed transaction results report whole-transaction mutation status.
Match actual post-COMMIT/failure results to factory-only attempt identity; waiting
cancellation must not cancel a transaction. Settle on the owning coordinator with
current retained-work state, yielding CA4-110 outcomes to PersistenceHealth. Reads,
no-op commits and already-closed refusals yield no health outcome. No automatic
retry; explicit retry opens a fresh connection for the next pending operation.
No global shutdown recovery, complete accounting inventory, global closure or live
HA lifecycle wiring. Expected files: storage/writer_host.py, async real SQL tests,
mutation/evidence/config/handoff. Verify five techniques and commit completed block.

## Checkpoint — dedicated writer and matched settlement, 2026-10-16

Parent 5397c0c; planning HEAD 907fdf2, read-only (initially clean; final CA4-111 UI/accessibility edits dirty). Added storage/writer_host.py:
one explicit factory/worker and one unsettled request, frozen typed transaction
results and factory-only attempt/completion identities. Busy guards prevent another
executor/payload backlog. SQL callbacks validate envelope/mutation declaration before
COMMIT. Immutable prepared refs remain owned by existing queues, no payload journal.

Shielded waits keep a cancelled waiter's transaction/handle alive. Settlement on the
owning loop requires the exact current handle and completed future result, with
current owner-retained-work state; it yields CA4-110 DurableWriteOutcome or None.
Setup failure with pending writes counts failed; exceptions through the primitive
are conservatively uncertain. Read/no-op/closed refusal exclusions preserved.
No automatic retry: retry_failed explicitly opens fresh connection. Close runs on
worker, is shielded/rejoinable, and never joins its thread on the coordinator.

Real SQL tests couple FactRetryQueue original bytes/marker to matched success and
owner ack; uncertain COMMIT/exact replay and real later write to PersistenceHealth;
overflow/failed payload retention at settlement; cancellation, rollback, BaseException,
foreign/early/copied/duplicate receipts, worker capacity, loop ownership and close.
38 focused tests. Existing primitives/queue/health rules unchanged. No new dependency,
schema, HA API, timing threshold, retry cadence, worker per request or planning edits.

Evidence in testing/WRITER_HOST.md and WRITER_HOST_MUTANTS.md. Mirror full suite:
2,236 passed in 15.98 s (seed3145), including the final 38 host tests.
Ruff lint/format 133 files; mypy 50 sources. Mutation final status 317/216 killed/
101 reviewed equivalents, zero timeout/error, plus 11 semantic/decorator seeds killed. One test-wait timeout was resolved by bounding test events
and rerunning the mutant. Initial Hypothesis fixture parameter issue corrected before
green baseline. No prior-production defect claimed. No live HA/Pi/push/deploy; mass
latency decision unchanged. Verified code/evidence/handoff committed automatically.

### Exact next action

Connect complete accounting obligations (accepted facts and independent audits,
continuity/loss records) to matched settlements before advancing watermark or proving
full recovery boundaries. The host does not know payload membership or issue complete
prefix proof: callback authors must report whole-transaction mutation, owners must
feed health and acknowledge only their matched committed work. Add durable source-ref/
loss/global invalidation and latest-value validity/recovery ownership before live HA
wiring. Actual lifecycle must settle and await/rejoin aclose; no clean-shutdown marker,
Layer6/8 health publication or automatic retry/probe is introduced by this host.

New-slice startup correction: reproduced thread-start failure retaining an orphan
WorkItem before fixing it. Failed submission now cancels queued callbacks/payloads,
closes the host permanently, and returns one matched failed completion only when a
durable write was pending; bare setup yields no health outcome. Close startup
failure likewise stops admission. Original domain queue work remains with its owner.
A fresh host is required after executor-start failure. This differs from explicit
retry_failed reconnect after an ordinary database failure. No production regression
or retry policy change is claimed.

Final planning check: HEAD still 907fdf2, now dirty only CA4-111 Layer8 phone/
accessibility/map-list text plus registry/backlog/review. Read owning Layer8 diff;
no Layer0 writer/health/accounting change or contradiction. Planning remains read-only.

Final actual-worktree verification: 2,236 tests passed in 16.56 s, seed3145;
Hypothesis storage redirected to /private/tmp, no fallback warnings. Ruff lint/
format 133 files, mypy 50 sources and git diff --check passed. Only the listed
host/tests/evidence/config/handoff files changed. No push/deployment.

## Checkpoint — critical review and compact matched accounting, 2026-10-16

Implementation parent `16d3b70`; planning `dfa779f` clean/read-only, map check:
8 layers, 133 contracts, 112 CA4 issues, 0 open. Risk-focused review of L1 fact/
state construction and L0 queue/cycle/continuity/SQL/writer found no new confirmed
defect in committed paths. See testing/LAYER01_REVIEW_ACCOUNTING.md for scope and
the accepted mass-eviction limitation; no live HA or hardware evidence was inferred.

Added storage/accounting_inventory.py: process-local accepted obligation IDs for
fact, independent audit, continuity and loss; original writer-attempt binding and
exact pre-COMMIT SQL membership check; resolution only after matched settlement.
Only pending IDs are retained. Resolved spans project as a new internal
DurabilityRange `accounted` status (written or loss-declared, possibly mixed),
with no false per-item `written` claim. Sparse pending items split spans; a trusted
future watermark owner can retire only a wholly resolved prefix after its own
durable receipt. No payload journal, SQL schema or HA entry point was added.

Focused inventory/continuity tests 78 passed. Final actual-worktree V3 suite:
2,248 passed in 11.36 s. Ruff lint and format pass on 135 files; mypy passes on
51 sources; git diff --check passes. Mutation review:
434 generated, 315 killed, 119 reviewed equivalents, zero timeout/error/no-test;
the one non-equivalent sparse-range survivor was killed by a regression rerun.
Five-method evidence and limitations are in the review note. Existing V2 and
planning were not edited; no push/deploy.

### Exact next action

Compose real idempotent fact plus independent audit/continuity/loss SQL under one
trusted transaction callback and matched accounting attempt. Ensure each admission
path registers its obligation and that a producer-complete barrier is explicit.
Implement durable source-ref/loss/global-invalidation storage and watermark-owner
settlement/retirement before live HA wiring; then latest-value validity/recovery.
The generic inventory alone cannot certify a SQL callback's truthfulness or a full
producer/HA intake. Continue measuring accepted mass-eviction latency in later
integration tests.

## Current task — durable ordinary queue-loss metadata

Owning contract: planning Layer 0 §§4.4, 4.6 and runtime queue-loss binding.
Implement a transaction-composable, durable bijection from `stream_ref` to
kind/WHAT/WHERE and append ordinary stream loss intervals. Exact replay is a
no-op; an extended pending interval may overlap a prior uncertain commit, with
coverage taking their union. A marker requires a binding in the same or an earlier
committed transaction. Verify rollback, replay and real SQLite persistence before
matched accounting integration. Expected files: sqlite_queue_loss.py, focused
storage tests, five-method evidence and handoff. Global epochs, callback membership,
watermark retirement and live HA admission remain next dependent blocks.

## Current task — durable open global overflow epoch

Planning Layer 0 §4.6 requires the global loss extent and separate baseline
invalidation position to be durable before facts relying on them. Add an
explicitly identified, single-open-epoch SQL row with exact replay and monotonic
extension/advancement. Preserve the opening identity across retry/restart; reject
another open epoch and changed data under an existing position. Exercise real
SQLite transaction composition and rollback. Do not infer closure from this row:
§4.6 requires fresh complete HA intake plus full-cycle accounting, whose owner
is still absent. Expected files: global loss SQL, tests, evidence, handoff.

## Checkpoint — durable open global overflow epoch, 2026-10-16

Implementation parent `c6cfedf`; planning HEAD `8ac56eb`, clean/read-only.
Planning changes since the last task concerned Layer 8 guided startup and did
not alter the owning Layer 0 contract. Added `storage/sqlite_global_queue_loss.py`:
one stable owner-assigned epoch id, a unique open slot, persistent first/last
loss and separate invalidation instant/append position. Exact replay is a
no-op; extent extension and invalidation advancement are monotonic. A different
open id, a closed id, regression or conflicting instant is rejected. The SQL
operation validates the stored epoch before extending it; corrupt durable
instants cannot become a base for new proof. It does not close an epoch or
certify baseline recovery. Transaction composition and rollback, restart
persistence and closed-slot behavior are covered by real SQLite tests.

Final actual-worktree suite: 2,284 passed, seed 3145. Ruff lint/format passed
on 139 files, mypy on 53 sources, `git diff --check` passed. Isolated mutation
campaign on final source: 149 generated, 121 killed, 28 reviewed equivalent,
zero timeout/error; equality-boundary and stored-corruption survivors were
killed by new tests. Five
techniques and design limits are in `testing/SQLITE_GLOBAL_QUEUE_LOSS.md`.
No planning or V2 edit, push, deploy, or live HA test.

### Exact next action

Define a trusted full-cycle/HA-intake closure owner and typed proof that all
accepted fact, independent audit and continuity/loss obligations through its
append boundary have matched durable outcomes. Then atomically store closure
identity/accounting and clear the open slot; continue per-key latest-value
invalidation/recovery storage. Connect the concrete transaction composer and
watermark retirement only after producer-complete accounting is established.

## Checkpoint — durable ordinary stream loss SQL, 2026-10-16

Planning HEAD `dfa779f`; its worktree gained unrelated Layer 8/CA4-113 edits
during this task, so it remained read-only. Added `storage/sqlite_queue_loss.py`
with two versioned tables and transaction-composable operations. Stream bindings
are durable and bijective across exact replay/restart. Ordinary stream loss
intervals require the binding in the same or an earlier transaction; exact
replay is a no-op and an extended uncertain interval appends an overlapping
row for later union. No SQL receipt, watermark or global invalidation is
inferred from these candidate operation results. Focused real-SQL tests cover
rollback, conflict, replay, long location keys and extreme instants. Evidence
is in `testing/SQLITE_QUEUE_LOSS.md`; mutation scope added to pyproject.

### Exact next action

Design and implement durable global overflow opening/advancement/closure and
per-key baseline invalidation, then compose fact, independent audit,
continuity and loss writes in one trusted callback tied to exact accounting
obligations. Establish a complete producer barrier and watermark-owner matched
settlement before any live HA wiring or historical proof claim.

## Current task — full-cycle append obligation inventory

Planning Layer 0 §§4.2, 4.4 and 4.6 require the closure boundary to include
later same-cycle DAG facts, not merely the intake ordinal. Before closure SQL,
add a coordinator-owned registration path that assigns one accounting item to
each accepted append position and seals only against the true completed-cycle
maximum. Reuse the existing complete-prefix accounting gate for matched durable
outcomes, keeping independent audits/continuity/loss in the same inventory.
This is an internal prerequisite; it does not certify a fresh HA intake or
authorize global closure. Expected files: append-accounting module, focused
behavioral tests, five-method evidence, mutation scope and handoff.

## Checkpoint — full-cycle append accounting, 2026-10-16

Implementation parent `47d14bd`; planning `8ac56eb` clean/read-only. Added
`storage/cycle_append_accounting.py`: synchronous registration of each accepted
fact or append-positioned audit at its original coordinator order, with an
accounting item from the existing shared inventory. Registration is contiguous
and duplicate-free; failed registration creates no obligation. Seal requires
the real completed-cycle maximum, including later DAG appends beyond intake,
and captures the full process-local accounting sequence. Independent audits,
continuity and loss declarations must be registered in that same inventory.
The snapshot delegates matched durable prefix checking to the existing gate;
it cannot prove HA freshness, producer completeness or global closure by itself.

Real SQLite/writer-host tests verify that facts, independent audits, a lost
fact and its loss declaration become accounted only after exact matched
receipts. Final V3 suite: 2,298 passed, seed 3145; Ruff lint/format on 141
files, mypy on 54 sources, diff check pass. Mutation: 146 generated, 93 killed,
49 reviewed equivalent survivors and 4 reviewed equivalent no-test constructor
mutations; no timeout/error. Five-method evidence and design limits are in
`testing/CYCLE_APPEND_ACCOUNTING.md`. No planning/V2 edits or live HA test.

### Exact next action

Build the fresh complete HA-intake evidence owner using staged binding/source
health results, then combine it with this full-cycle append snapshot and matched
accounting/queue-loss state. Only then issue a closure candidate and persist its
intake identity/accounting acknowledgement atomically while clearing the global
open slot. Continue durable per-key baseline invalidation and recovery.

## Current task — complete intake evidence boundary

Planning Layer 0 §§4.4 and 4.6 require a fresh HA intake with valid source
health and one explicit availability result for every staged read binding before
global closure. No Layer 2 read-binding registry or HA intake adapter exists yet
in this implementation worktree. Add a pure collector tied to one cycle and
generation that validates exact staged-binding membership and produces a bounded
identity for later closure composition. Keep adapter freshness and active
generation verification as explicit integration duties; do not label a bare
`CycleInputBarrier` complete. Expected files: runtime intake evidence, focused
tests, mutation/evidence/config/handoff.

## Checkpoint — complete intake evidence boundary, 2026-10-16

Implementation parent `6a4e7c8`; planning HEAD `03c7595`, clean/read-only.
Planning changes since the prior task concerned Layer 8 diagnostics and did
not change the owning Layer 0 intake/closure contract. Added
`runtime/intake_evidence.py`: a one-shot collector tied to a cycle and staged
generation, with exactly one explicit boolean availability for every declared
read binding. Valid source health and matching intake barrier issue a compact
fingerprinted evidence value; failure consumes the collector. Unavailable
individual channels count as results. Raw HA values are not retained.
The adapter must still prove fresh HA origin, active generation and complete
staged read-binding inventory; these are trusted integration inputs, not
properties inferred from a barrier or this pure collector. No durable global
closure or HA wiring was added.

Focused evidence and five-method mutation review are in
`testing/INTAKE_EVIDENCE.md`. Final V3 suite: 2,320 passed, seed 3145;
Ruff lint/format on 143 files, mypy on 55 sources, `git diff --check` pass.
Mutation: 166 generated, 98 killed, 68 reviewed equivalents, zero timeout/
error/no-test. No planning/V2 edits or live HA/hardware intake.

### Exact next action

Match this intake evidence to the original completed-cycle append snapshot and
the same inventory's settled full prefix, then check no further global loss
occurred while establishing that boundary. Persist closure identity and
accounting acknowledgement atomically while clearing the open global slot;
continue durable per-key baseline validity/recovery.

## Checkpoint — durable global closure primitive, 2026-10-16

Implementation parent `53532eb`; planning HEAD `03c7595`, clean/read-only.
Planning Layer 0 §4.6 remains authoritative. Added
`storage/sqlite_global_queue_closure.py`: composition requires the original
complete intake barrier in the completed-cycle append snapshot, an intake
after invalidation and every known loss, and the same inventory's fully
accounted prefix. The SQL operation compares the entire persisted open epoch
and atomically stores an intake/accounting receipt while clearing its open
slot. Exact replay is inert; changed/foreign epochs and mismatched or damaged
receipts reject. Rollback leaves both receipt and open slot unchanged. Tests
include a real matched writer receipt for a later same-cycle DAG append.

This is an internal storage primitive, **not live global closure or a coverage
claim**. A concurrent in-memory queue overflow can arise after composition and
before SQL commit; the persisted CAS cannot detect it. The future queue owner
must provide a nonblocking loss/closure fence covering that interval and the
crash window. HA freshness, active generation, full producer inventory,
truthful matched SQL receipts and per-key baseline validity also remain owner
work. See `testing/GLOBAL_QUEUE_CLOSURE.md` for five-method evidence and exact
limits. No planning/V2 edit or live HA/hardware test.

Focused tests: 17 passed. Final full V3 suite: 2,337 passed, seed 3145;
Ruff lint/format on 145 files, mypy on 56 sources, `git diff --check` pass.
Mutation in an isolated copy: 151 generated, 116 killed, 35 reviewed
equivalents; no timeout/error.

### Exact next action

Design the queue-owner loss/closure fence so admissions remain nonblocking
while a new overflow cannot be hidden by an in-flight close, including restart
after an uncertain commit. Then connect the closure primitive to exact matched
durable accounting and continue per-key baseline invalidation/recovery. Do not
publish global coverage from this primitive alone.

## Checkpoint — durable per-key baseline validity, 2026-10-17

Implementation parent `3fbb573`; planning HEAD `03c7595`, clean/read-only.
Layer 0 §4.6 still owns global closure and per-key recovery. The previous
closure SQL compare-and-set cannot detect a new *in-memory* overflow while its
worker commit is in flight; a single process-local version check does not close
that race. No live closure wiring or coverage publication was added.

Added `storage/sqlite_baseline_validity.py`: one compact key-to-cycle-fact
reference for the latest acknowledged seed, with exact state fact bytes and
cycle marker checked before write. A seed must follow the latest persisted
global invalidation. The read check compares each key against the latest
durable invalidation; further invalidation or a newer global epoch makes old
seeds noncurrent without scanning all keys. Older late acknowledgements cannot
roll a newer seed back. No second fact payload queue or live-state mutation.
Hardened `GlobalEpochWrite` so each newly opened epoch has a later invalidation
position than prior epochs; this preserves a single latest generation. Updated
the affected earlier storage fixtures to use genuinely later epochs.

The future owner must compose seed metadata with its cycle fact batch in the
same transaction and acknowledge both only after the matched writer COMMIT;
calling the seed primitive after an older fact commit alone is not sufficient
to claim the specified atomic baseline recovery. Fresh producer authority,
fair capacity-aware scheduling, the global closure admission/crash fence and
coverage integration remain outstanding. See `testing/BASELINE_VALIDITY.md`.
No planning/V2 edit or live HA/hardware test.

Focused storage tests: 55 passed; final full V3 suite: 2,357 passed, seed 3145.
Ruff lint/format on 147 files, mypy on
57 sources, `git diff --check` pass. Mutation in an isolated copy: 300
generated, 245 killed, 55 reviewed equivalents; no timeout/error.

### Exact next action

Build the coordinator-owned transactional composition that binds cycle facts,
loss declarations, baseline validity and exact accounting receipts to the
same ordered write. Resolve the nonblocking global closure fence, including
overflow during commit and restart after uncertain outcomes, before invoking
the closure SQL or publishing historical completeness.

## Review checkpoint — overflow during global-close COMMIT, 2026-10-17

Implementation HEAD `4e074d8` clean at start. Planning HEAD `a48a7a1`
clean/read-only; intervening Layer 6 preferences do not change Layer 0 §4.6.
The user explicitly asked to address overflow during closure COMMIT while
admission remains nonblocking. A deterministic local probe with the real fact
queue and SQLite writer held the close transaction, admitted a new overflowing
fact on the coordinator thread, then let the old close commit. The queue's loss
advanced to `(11, 1)` while the durable epoch slot became NULL with one closure
receipt. The stored CAS sees only the earlier persisted loss. No live HA test.

`reviews/GLOBAL_CLOSURE_COMMIT_RACE_20261017.md` records the trace and crash
window: a process-local version check after COMMIT cannot repair a crash before
the new loss write. A finalization transaction moves, but does not eliminate,
that interval. Under a strict same-epoch-open rule, serializing admission with
SQLite COMMIT would let storage block admission. A boundary-position cut can
keep admission nonblocking and use a new epoch plus the unadvanced continuity
watermark/process-interruption gap to preserve conservative reads, but needs
approval because §4.6 presently says a further loss while closure is being
established leaves the original global gap open. No runtime code or spec was
changed and no full suite/mutation was rerun for this document-only review.

### Exact next action

Obtain the product decision between the append-boundary cut and literal
same-epoch semantics, then implement the selected owner protocol with forced
interleaving/crash tests before live closure dispatch. Until then, keep the
closure SQL unconnected and publish no global coverage from it.

## Checkpoint — CA4-117 append cut, 2026-10-17

Planning HEAD `9b93c16`, clean/read-only, approved the two CA4-117 ordering
conditions in Layer 0 §4.6. Implementation parent `3ab41ce` was clean. The
fact queue now cuts at an original completed-cycle boundary only with an idle
owner, acknowledged old global marker and no pending fact through B. Admission
of later work continues. Its first later loss, including ordinary stream
eviction, creates a separate global epoch; facts cannot lease during the close
or before a marker-only new opening is acknowledged. A failed/uncertain close
retains the cut for exact SQL retry. This does not block admission.

A forced SQLite worker interleaving held the closing transaction while the
queue lost a later fact. It verified old closure receipt, separate new open
slot, opening order, and the rollback/retry branch. Runtime tests also cover
retained later facts, zero/one append boundaries, at-B rejection and opening
retry. See `testing/GLOBAL_CLOSURE_CUT.md` for five-method evidence and limits.
Final full V3 suite: 2,365 passed with seed 3145; four targeted mutants killed;
Ruff lint/format and mypy on 57 source files passed; diff check passed.
No live HA adapter or coverage publication was added. Full producer inventory,
matched accounting to the closure operation, stable new epoch ID, continuity
watermark, interruption-gap restart and diagnostics still need composition.

### Exact next action

Build the coordinator-owned composition that passes the *same* completed-cycle
snapshot to the queue cut and closure SQL, settles the old close and new opening
from exact writer attempts, and persists loss/continuity metadata before later
fact batches. Test a real restart after closure COMMIT but before the new opening.
Until that composition exists, do not publish historical completeness.

## Checkpoint — matched global close/open sequence, 2026-10-17

Implementation parent `0750f87`, clean; planning `9b93c16`, clean/read-only.
Added `storage/global_closure_sequence.py`: it composes the proof-bearing close
before cutting the same `FullCycleAppendSnapshot.completed` boundary in the
queue. One host dispatch/settlement owns the exact old close; failures keep the
cut, and a post-COMMIT lost acknowledgement resolves by exact replay. After
settlement it leases a marker-only new opening with an ID stable across retries.
A further loss while opening is in flight keeps facts gated and extends that
same durable new epoch before facts become leaseable. No admission waits on SQL.

SQLite worker tests cover successful close/open, rollback retry, post-COMMIT
lost acknowledgement, and marker growth during opening. A reopened database
after old close but before new opening shows one closed old epoch, no new epoch,
and a last durable watermark before the later loss. This is storage-state
evidence, **not** a implemented startup interruption or coverage projection.
See `testing/GLOBAL_CLOSURE_SEQUENCE.md` for five-method evidence. Full V3 suite:
2,372 passed, seed 3145; four targeted mutants killed; Ruff lint/format,
mypy on 58 sources and diff check passed. No planning/V2 edit or live HA test.

### Exact next action

Add startup recovery that durably opens a process interruption from the last
acknowledged continuity watermark before historical reads, including the window
after a closed old epoch but before a new opening. Then compose the new loss
declaration with the common accounting inventory/watermark owner and wire the
sequence to the real HA lifecycle; keep global coverage unpublished until then.

## Checkpoint — hard-crash startup interruption opening, 2026-10-17

Implementation parent `8c5b7f0`, clean; planning `9b93c16`, clean/read-only.
Added `storage/sqlite_process_interruption.py`: one open process gap is inserted
from the last durable continuity watermark read in the same SQL transaction.
No watermark leaves a null/unknown start. Repeated startup/replay preserves the
first gap's ID and start, including after watermark advancement. Added
`storage/startup_interruption_gate.py`: a fresh gate refuses durable opening
access until its exact worker attempt settles after COMMIT. Rollback keeps it
closed; a lost post-COMMIT acknowledgement is reconciled by exact replay.

The CA4-117 database-reopen test now runs startup opening after the old global
epoch closes and before the new opening, obtaining an interruption start before
the lost item. The operation is hard-crash only. No orderly-stop preference,
fresh-intake closure, historical read adapter or HA lifecycle wiring exists;
the future reader must require the gate and treat null start as unknown.
See `testing/PROCESS_INTERRUPTION_STARTUP.md`. Full V3 suite: 2,379 passed,
seed 3145; four targeted mutants killed; Ruff lint/format on 154 files,
mypy on 60 sources and diff check passed. No planning/V2 edit or live HA test.

### Exact next action

Implement durable closure of the process interruption from one newly completed
HA intake snapshot, then connect its open/close gate to historical coverage.
Add the orderly-stop boundary separately, and bind post-B loss declarations to
accounting before allowing the continuity watermark to pass them. Do not
publish historical completeness until those paths are composed.

## Checkpoint — durable process interruption closure, 2026-10-17

Implementation parent `2f17683`, planning `9b93c16` clean/read-only. Added
atomic SQL closure from an immutable complete-intake identity, exact replay,
conflict and newer-gap rejection. The startup gate now waits for matched closure
settlement and projects its open/closed process gap into historical coverage,
while requiring caller-supplied trust for all other metadata. A null start
remains unknown for reads touching the pre-closure interval. Tests cover
rollback, lost post-COMMIT acknowledgement, temporal boundary, stale replay,
and historical projection. See `testing/PROCESS_INTERRUPTION_CLOSURE.md`.
The future HA adapter still must prove the intake was newly completed from the
active generation; no HA lifecycle or historical read is wired. Full V3 suite:
2,386 passed, seed 3145; seven targeted mutants killed. Ruff, mypy and diff
check verified with this checkpoint. No planning/V2 edit or live HA test.

### Exact next action

Wire the fresh HA intake provenance and startup gate to the real historical
reader before it can publish completeness. Implement orderly-stop boundary and
post-B loss declaration accounting separately; neither is implied by process
closure alone.

## Checkpoint — persisted process interruption history, 2026-10-17

Implementation parent `03a3689`, planning `9b93c16` clean/read-only. Added
`storage/process_interruption_history.py` and a gate-prepared process-scope SQL
read. It evaluates older persisted interruptions as well as the current
opening/closure; an uncertain current closure remains open until matched
settlement. A stale gate or malformed boundary yields unknown metadata. The
reader validates all stored timestamps before retaining only intersecting gaps,
so lexical SQL filtering cannot hide corruption. See
`testing/PROCESS_INTERRUPTION_HISTORY.md` for scenarios and five-method evidence.
No full `HistoricalReadResult` or HA intake adapter exists yet. The compact
inventory's `accounted` ranges may contain declared loss and cannot alone
prove the all-written drain needed for an orderly observation stop. Full V3
suite: 2,390 passed, seed 3145; 11 targeted mutants killed. Ruff, format,
mypy on 61 sources and diff check passed. No planning/V2 edit or live HA test.

### Exact next action

Develop a drain proof that distinguishes written items from declared loss,
then record and consume the separate orderly observation stop. Build the real
HA intake adapter and full historical reader only with active-generation and
source-health provenance; preserve the startup gate before completeness.

## Checkpoint — compact all-written orderly drain proof, 2026-10-17

Implementation parent `d88959c`, planning `9b93c16` clean/read-only. The
accounting inventory now freezes admission at a final process-local barrier,
retains the first matched loss-declared sequence across range retirement, and
issues a factory-only all-written drain proof only after all obligations are
settled, the producer inventory is affirmed complete, and no blocker remains.
A failed/rolled-back loss write does not taint the drain; a later matched
written retry can finish it. No stop marker is written and no HA lifecycle
freeze is wired; the owner must still establish complete registration and
truthful SQL membership. See `testing/ORDERLY_DRAIN_PROOF.md`.
Full V3 suite: 2,394 passed, seed 3145; five targeted mutants killed. Ruff,
format, mypy on 61 sources and diff check passed. No planning/V2 edit or live
HA test.

### Exact next action

Bind this proof to a durable observation-stop record and consume it atomically
when startup opens the next interruption. Ensure the marker is matched to its
own final barrier and cannot be reused after an uncertain startup. Keep the
independent single-use `CleanShutdownMarker` separate.

## Checkpoint — durable orderly observation stop, 2026-10-17

Implementation parent `66a8370`, planning `9b93c16` clean/read-only. Added a
single-slot orderly observation stop from the all-written drain proof. Exact
replay is a no-op; conflicting stop, open process gap, or stop before the
durable watermark rejects. Startup opening atomically consumes a valid stop
and uses it as the next gap start; malformed/stale/absent stop falls back to
the hard-crash watermark. Opening rollback preserves the marker, while a
post-COMMIT replay sees the already-open gap. `OpenStartupInterruption` is the
new name; `OpenHardCrashInterruption` remains an internal alias. This marker
does not affect the separate previous-cycle `CleanShutdownMarker`.
See `testing/ORDERLY_OBSERVATION_STOP.md`. Full V3 suite: 2,400 passed, seed
3145; 15 process-gap mutants killed. Ruff, format, mypy on 61 sources and
diff check passed. No planning/V2 edit or live HA test.

### Exact next action

Wire the startup/open, fresh-intake close and orderly-stop operations to one
real HA lifecycle coordinator with admission frozen during drain. Establish
the active-generation/source-health provenance of HA intake before closure,
then compose process, clock, queue and required-stream coverage with records
and retention in the full historical reader. Keep incomplete/unknown results
until every required boundary is durably acknowledged.

## Checkpoint — process-local continuity gate through stop, 2026-10-18

Implementation parent `f7f395b`, planning `9b93c16` clean/read-only. Extended
`StartupInterruptionGate` to require a durable closure and a final instant no
earlier than that closure before freezing its
accounting inventory, block historical reads during drain, dispatch the
all-written orderly stop, and publish it only after matched writer settlement.
An uncertain post-COMMIT stop is replayed with the same operation and a fresh
proof check. The next startup already consumes its durable stop atomically.
See `testing/PROCESS_CONTINUITY_GATE.md` for five-method evidence and scope.
Full V3 suite: 2,403 passed, seed 3145; 19/19 targeted process-gap mutants
killed. Ruff, format, mypy on 61 sources and diff check passed. No planning/V2
edit or live HA test.

### Exact next action

Build the HA lifecycle adapter that snapshots the active Layer 2 `ReadBinding`
inventory, reads every binding freshly from HA with source-health/generation
provenance, and hands a complete intake to closure. Connect real producer
admission ownership to the drain so inventory completeness and no later writes
are established. Until both are true, the gate cannot certify an actual HA
startup or shutdown. Then connect the full historical reader with all required
gap scopes, records and retention.

## Checkpoint — staged Layer-2 read binding inventory, 2026-10-18

Implementation parent `9c7152d`, planning `9b93c16` clean/read-only. Added
`runtime/read_binding_inventory.py` with the three Layer-2 §3 `ReadBinding`
shapes and immutable candidate Sensor inventory. Its membership is by stable
Sensor ID, so multiple Sensor paths can share one HA entity. Identifiers,
source tags, nested paths, immutable tuple membership and duplicate IDs are
validated. This is candidate staging data, not an active-generation or fresh
HA-read certificate; no closure path consumes it yet. See
`testing/READ_BINDING_INVENTORY.md` for five-method evidence. Full V3 suite:
2,419 passed, seed 3145; four of four targeted mutants killed. Ruff, format,
mypy on 62 sources and diff check passed. No planning/V2 edit or live HA test.

### Exact next action

Connect the candidate inventory to an actual Layer-2 generation activation
owner. Build the HA adapter that reads each active binding anew from HA's
in-memory state/pre-DAG calendar extraction, runs its Layer-2 interpretation,
checks source health and a generation fence, and then seals one collector with
an explicit result for every Sensor. Only that provenance may feed process-gap
closure or global-overflow closure. The producer admission/drain ownership and
full historical reader remain subsequent integration work.

## Checkpoint — active-inventory intake coordination, 2026-10-18

Implementation parent `244ae6b`, planning `9b93c16` clean/read-only. Added
`runtime/active_intake.py` around the staged read inventory and existing
`HAIntakeCollector`. It samples source health before/after, asks the supplied
reader once per Sensor, records explicit unavailable results, and rejects a
visible active pointer change before sealing. A same-ID replacement fails.
The supplied current-inventory/read/health ports are not yet connected to a
durable composed-generation owner or HA; the check is no atomic cycle lease or
proof of fresh HA data. See `testing/ACTIVE_INTAKE_COORDINATION.md` for limits
and five-method evidence. Full V3 suite: 2,429 passed, seed 3145; five of five
targeted mutants killed. Ruff, format, mypy on 63 sources and diff check
passed. No planning/V2 edit or live HA test.

### Exact next action

Implement the HA read adapter for state and attribute bindings from HA's
in-memory State registry, plus Layer-0 pre-DAG calendar `active_now` extraction;
feed raw values through each staged Layer-2 interpretation to the coordinator.
Connect source-health and active inventory ports to the composed activation
owner with a cycle-held view. Do not hand the resulting intake to durable
closure until those provenance and lease conditions are established. Then
connect admission/drain ownership and the full historical reader.

## Checkpoint — HA in-memory binding reader, 2026-10-18

Implementation parent `8f4e75b`, planning `9b93c16` clean/read-only. Added
`adapters/ha/binding_reader.py`: state and attribute bindings read their
declared path through an HA State-registry-shaped port on every Sensor read.
Missing/unreadable paths yield explicit unavailable without interpretation;
present raw values go to the supplied Layer-2 interpretation port. A calendar
binding requires a separate ready `active_now` extraction port; absent port
aborts, failed extraction is unavailable, and successful empty windows reach
interpretation. This adapter can feed `collect_active_intake`, but the V3 test
environment lacks Home Assistant and tests use fake State objects. Neither
interpretation registration, calendar cache, source-health authority nor the
composed generation lease is wired. See `testing/HA_BINDING_READER.md` for
five-method evidence. Full V3 suite: 2,439 passed, seed 3145; six of six
targeted mutants killed. Ruff, format, mypy on 64 sources and diff check
passed. No planning/V2 edit or live HA test.

### Exact next action

Implement or connect Layer-2 interpretation for the staged Sensor definitions
and Layer-0's ready calendar `active_now` extraction. Bind those to a composed
generation owner that holds a stable cycle view and supplies authoritative
source health; then exercise the complete intake with real HA State objects in
an isolated V3 HA test harness. Only after that provenance is verified should
the intake feed durable process/global-gap closure. Producer admission/drain
ownership and the full historical reader remain further integration work.

## Checkpoint — Layer-2 exact mapping interpretation, 2026-10-18

Implementation parent `89be171`, planning `9b93c16` clean/read-only. Added
`runtime/mapping_interpretation.py`: configured outputs are Layer-1-validated
and deeply frozen during staging, while runtime exact-string lookup returns
the mapped value, an explicit default, or unavailable under `NO_DEFAULT`.
`default=None` is an available null value. Non-string raw input returns
unavailable with a type diagnostic marker. The result is prepared value
evidence, not a full `HouseFact`; interpretation registry, numeric/bucket/
calendar variants, Sensor provenance and diagnostic delivery remain unwired.
See `testing/MAPPING_INTERPRETATION.md` for five-method evidence. Full V3
suite: 2,451 passed, seed 3145; seven of seven targeted mutants killed.
Ruff, format, mypy on 65 sources and diff check passed. No planning/V2 edit
or live HA test.

### Exact next action

Implement the strict numeric parser and Numeric/Bucket interpretation from
Layer 2 §4, including staged unit-contract conversion and thresholds. Then
implement KeywordClassifier/CalendarInterpretation and Layer-0's ready
`active_now` extraction. Stage each Sensor's binding and interpretation as
one validated generation before binding the HA reader to a composed-cycle
lease and authoritative source health. Do not use intake to close durable gaps
until that complete provenance is proven in an isolated HA harness.

## Checkpoint — real HA V3 bootstrap, 2026-10-18

User redirected work to completing Layer 0/1 against real HA. Added an isolated
HA 2026.6.3 Docker lab on port 18823, a V3 HA manifest/root setup, and a
bootstrap owner that prepares continuity/process schema through the SQLite
writer and durably opens the process interruption before exposing runtime state.
The root integration closes only the worker on HA stop; it does not claim an
orderly observation stop without a producer drain. HA installed pinned rfc8785
after the live first-load failure exposed its missing manifest declaration.
Live restart reused the one open gap, and a test-only HA component confirmed
state, attribute and missing-entity reads from actual HA State objects. See
`testing/HA_REAL_BOOTSTRAP.md`. Full V3 suite: 2,456 passed; two targeted
mutants killed; Ruff, format and mypy passed. The isolated lab remains running.

Layer 0/1 are still incomplete. No durable composed-generation manifest, active
Sensor registry, authoritative source health/cycle lease, full producer
admission/drain, historical reader, or end-to-end close exists. Do not feed a
collector-made `CompleteIntakeEvidence` directly to durable closure as if this
HA bootstrap had certified it. Next: implement the durable composed-generation
activation and cycle-held Layer-2 Sensor inventory, then read the complete
inventory from this HA lab and bind its health/lease proof to closure. Review
producer drain before claiming orderly shutdown. No V2 deployment or push.

## Checkpoint — atomic composed-generation SQL, 2026-10-18

Continued the user-directed Layer 0/1 and real-HA path from `b5651a7`.
Planning `9b93c16` clean/read-only; L0 §4.7 and L2 §2.5 checked. Added
`storage/sqlite_composed_generation.py`: append-only manifest/layer records,
exact five-reference resolution, latest-parent CAS, nondecreasing effective
time, exact replay, immutable canonical definition bytes and same-transaction
owning-layer invalidation callbacks. Conflicts and failed callbacks roll back.
HA startup prepares both schema tables, without creating a synthetic manifest.
Live HA 2026.6.3 restart showed both tables, zero manifests and interruption 1
still open. See `testing/COMPOSED_GENERATION_SQL.md` for limits and five-method
evidence. Full V3 suite: 2,475 passed; 5 targeted mutants killed; Ruff and
mypy on 68 sources passed. No planning/V2 edit or push.

This is storage mechanism, not a completed composition activation. Layer-specific
staging/validation, actual fingerprints, impact confirmation, authenticated
actor, cycle-clock provenance, a trusted SQL receipt, bootstrap decode and
all-layer pointer swap remain missing. Do not treat a public manifest value or
SQL operation as an active generation. Next: add a strict bootstrap read and
rebuild path for all layer records, then a cycle-held activation owner that
accepts only a matched durable commit; connect HA intake only after complete
Layer-2 Sensor staging and source-health authority exist. Process closure and
orderly shutdown remain blocked until their producer/accounting proofs exist.
## Checkpoint — strict composed-generation bootstrap read, 2026-10-19

HA startup now reads the latest durable manifest and its five referenced layer
records on the existing serialized SQLite worker, after opening the process gap.
The read rejects duplicate JSON keys, noncanonical bytes, malformed manifest
fields, inconsistent indexed metadata, absent layer records and mismatched layer
fingerprints. An empty history yields no candidate; a corrupt latest manifest
fails startup rather than falling back to an older generation. The resulting
`UnvalidatedComposition` is detached storage evidence only. No Layer-2–6 semantic
staging, impact classification, cycle pointer swap, or intake authority is implied.

Focused read/HA tests: 19 passed. Full V3 suite: 2,489 passed (seed 3145).
Ruff lint and mypy passed. Formatting passed on all five touched Python files;
the repository-wide format check still reports 17 previously unformatted files
outside this slice. Three targeted read-integrity mutants were killed. See
`testing/COMPOSED_GENERATION_READ.md` for decision-table, boundary, MC/DC and
property evidence. Next: implement real Layer-2–6 candidate validators and
cross-layer staging before any HA generation is activated or its startup gap
is closed.

## Checkpoint — Layer-2 calendar interpretation, 2026-10-19

Planning `9b93c16` clean/read-only; implementation parent `95677ab` clean.
Added `runtime/calendar_interpretation.py`: a staged immutable keyword classifier
uses NFKC, casefold and whitespace collapse; it rejects incomplete priority,
empty keyword lists, any normalized-empty keyword and category values outside
Layer-1's HouseFact value domain. `CalendarInterpretation` classifies only
Layer-0-supplied active `CalendarWindow` summaries, returns unavailable for no
match, and diagnoses invalid runtime input. A test routes the tuple through the
HA binding-reader port without querying HA's state registry. This is genuine
Layer-2 interpretation, not a Sensor generation or manifest activation.

Full V3 suite: 2,503 passed, seed 3145. Ruff lint, touched-file format,
mypy on 69 sources and diff check passed. Three targeted mutants killed.
Five-method evidence: `testing/CALENDAR_INTERPRETATION.md`. No live HA test,
planning edit, V2 edit, push or deployment. Next: finish strict numeric/bucket
interpretation with explicit unit contracts, then stage complete Sensor
definitions and their cross-layer dependencies before activating a real
composed generation. The process gap remains open until producer/HA authority
and full intake proofs are in place.

## Checkpoint — Layer-2 quantitative interpretation, 2026-10-19

Continued from committed `a7642bd`. Added `runtime/numeric_interpretation.py`:
strict ASCII-decimal/non-boolean finite numeric parsing, a frozen core unit
registry, exact source/canonical pair and conversion-ref staging, numeric
output, and total ordered bucket interpretation. Invalid raw or converted
numbers become unavailable with a diagnostic; malformed configuration rejects
staging. This module does not validate a Sensor's HA state-unit metadata,
attribute binding authority, numeric bounds, source age, or typed consumers.
Those must be checked when complete Sensor definitions are staged; no
configuration manifest or HA intake was activated.

Full V3 suite: 2,543 passed, seed 3145. Ruff lint and touched-file format
passed; mypy found no issues in 70 sources; diff check passed. Three targeted
numeric mutants killed. Five-method evidence:
`testing/NUMERIC_INTERPRETATION.md`. No live HA test, planning/V2 edit, push
or deployment. Next: stage complete Layer-2 Sensor definitions with binding/
interpretation compatibility and HA source-unit checks, then resolve claims,
spatial references and downstream dependencies in the composed generation.

## Checkpoint — Sensor input staging and live HA unit gate, 2026-10-19

Continued from `3fddeb7`, with planning `9b93c16` clean/read-only. Added
`runtime/sensor_input_staging.py`: binding and interpretation are paired at
staging, quantitative paths require a staged unit contract, HA-state authority
checks the declared/source unit against staged HA metadata, and declared
attribute authority requires an attribute binding. `HABindingReader` now runs
an optional current-State source check before raw interpretation, refusing a
changed/missing quantitative HA unit. The test-only V3 HA component exercised
this with actual HA State objects: `20.5 °C` decoded, changed `68 °F` refused.
The isolated HA 2026.6.3 log showed
`HEIMA_V3_LAB_NUMERIC_UNIT_GATE_PASS` and the prior binding-reader marker.
Read-only DB inspection: zero manifests; process gap `(1, 1)` still open.

Full V3 suite: 2,560 passed, seed 3145. Ruff lint, touched-file format, mypy
on 71 sources and diff check passed. Four targeted mutants killed. Five-method
evidence and exact limitations: `testing/SENSOR_INPUT_STAGING.md`.
This is a validated input candidate, not a full Sensor/RegistryGeneration:
Room/Zone/Topology, producer claims, physical-evidence rules, bounds/age,
source-shape diagnostics and downstream dependencies remain. No composed
manifest was created, no intake was admitted, and no gap was closed. Next:
stage complete Sensor definitions and the Layer-2 registry against candidate
spatial inventories, then build cross-layer validation before activation.

## Checkpoint — Layer-2 Room candidate inventory, 2026-10-19

Continued from `7afdee8`, planning `9b93c16` clean/read-only. Added
`runtime/room_staging.py`: immutable Room definitions keep floor/enclosure
in Heima; candidate staging checks linked HA areas against an explicit area
snapshot, unique Room and area ids, required explicit names without an area,
and effective-name collisions after trim/NFC/casefold. No live HA lookup is
performed in evaluation. This is a Room candidate inventory, not the full
Layer-2 RegistryGeneration or an active composed manifest.

Full V3 suite: 2,576 passed, seed 3145. Ruff lint, touched-file format,
mypy on 72 sources and diff check passed. Three targeted mutants killed.
Five-method evidence: `testing/ROOM_STAGING.md`. No live HA test for this
slice, planning/V2 edit, push or deployment. Next: stage Sensor definitions
against this Room inventory and candidate Zone/Topology declarations, then
compose producer claims and downstream references before activation.

## Checkpoint — Layer-2 Sensor definition candidates, 2026-10-19

Continued from `8f3d1a5`. Added `runtime/sensor_staging.py`: Sensor definitions
combine staged HA input with Location, fact type, reliability, optional
age/bounds, physical-evidence metadata, related opening and presentation
name. Candidate staging checks unique Sensor ids and `(fact_type, Location)`
claims, reserved core fact ownership, Room/Zone references, opening identity,
owner room and passage exclusion, physical-evidence namespace/scope/admission,
and numeric/cardinality constraints. The Room name validator is reused for
Sensor explicit names. Person evidence is rejected until its explicit
classification normalizer exists. Zone ids and opening references are
candidate declarations, not yet authenticated staged Zone/Topology records.

Full V3 suite: 2,598 passed, seed 3145. Ruff lint, touched-file format,
mypy on 73 sources and diff check passed. Four targeted mutants killed.
Five-method evidence: `testing/SENSOR_CANDIDATE_STAGING.md`. No live HA test
for this slice, planning/V2 edit, push or deployment. Runtime age/bounds
gates, source-shape diagnostics, Zone/Topology/Fusion/Actuator/formula
staging and cross-layer impact remain. No manifest was created or activated;
the HA lab still has zero manifests and an open process gap from the prior
live check. Next: stage authentic Zone/Topology declarations and finish the
Layer-2 registry generation; then compose all-layer validation and activation.

## Checkpoint — full V3 critical review and Zone candidate staging, 2026-10-19

Started from implementation `b064f60` and planning `9b93c16`, both clean.
Reviewed the V3 source tree, its HA bootstrap and tests against current Layer
0/1/2 authority. `testing/V3_FULL_REVIEW_20261019.md` separates demonstrated
defects, missing contract paths and integration risks, and gives the dependency
plan to an actual manifest-backed HA cycle and complete historical read. No
critical defect was demonstrated in a claimed active path: the current runtime
still has no active manifest, and process coverage remains conservatively open.
The prior live observation of zero manifests was not rechecked in this slice.

Added `runtime/zone_staging.py`: immutable candidate Zones and closed role
bindings resolve against staged Rooms, enforce identity/name/membership and
thermal exterior rules, and derive default or selected thermal membership.
This remains candidate data, not an authenticated RegistryGeneration or a
manifest activation. Evidence: `testing/ZONE_STAGING.md`; 12 targeted tests,
2,610 full V3 tests (seed 3145), three targeted mutants killed, Ruff lint,
touched-file format, mypy on 74 sources and diff check passed. Repository-wide
format check still reports four pre-existing files outside this slice. No live
HA, crash, planning or V2 change was made.

Next: stage authentic Topology against these Room/Zone candidates, then replace
Sensor's declaration-only spatial inputs with those staged records. Continue
Fusion/Actuator/formula and cross-layer staging before any composed activation.

## Checkpoint — Topology candidate staging, 2026-10-19

Continued from committed `1356b73`; planning remains `9b93c16` and was
read-only. Added `runtime/topology_staging.py`: immutable Openings are checked
against staged Rooms; connections, exterior-facing exposure, enclosure and
floor views are derived and read-only. Passage, floor and closed-vocabulary
rules follow planning Layer 1 §7. No topology id, live opening state or
independently authored connection was introduced. This is still a candidate,
not a durable Layer-2 RegistryGeneration.

Evidence: `testing/TOPOLOGY_STAGING.md`; 11 targeted and 2,621 full V3 tests
passed (seed 3145), three targeted mutants killed, Ruff lint, touched-file
format, mypy on 75 sources and diff check passed. The prior repository-wide
format check reported four older files; no live HA/crash test or V2/planning
edit was made. Next: replace Sensor candidate zone-id/opening declarations
with authenticated `StagedZoneInventory` and `StagedTopology` inputs, then
continue Layer-2 fusion and cross-layer staging. No manifest or gap closure.

## Checkpoint — review correction and evidence baseline, 2026-10-19

The developer approved a corrected dependency order: stabilize existing defects
and evidence, then complete Layer 0/1 contracts and real HA cycle ownership;
implement only the Layer-2 ingress needed for that HA boundary before building
the complete Layer-2–6 composition. The prior review document is marked
preliminary; its ordering is not the current plan. Planning remains at
`9b93c16`, read-only. An Opening effective-name collision remains a demonstrated
staging defect; composed names require a renderer/locale source before this can
be called fully fixed. No candidate has been activated and no process gap closed.

The previously uncommitted Sensor follow-up now requires staged Zone and
Topology objects that share the identical staged Room inventory, replacing
free-form spatial declarations. The focused tests cover mismatched snapshots,
registered/unregistered Zones and owner-room Openings. Evidence is appended to
`testing/SENSOR_CANDIDATE_STAGING.md`.

Ten targeted mutation scripts now verify a green unmutated baseline and require
an actual pytest test failure rather than accepting any nonzero exit. Their 34
existing application mutants passed this stricter gate; four isolated gate
mutants were killed after the tests were strengthened. Evidence and remaining
limits: `testing/MUTATION_EVIDENCE_GATE.md`. Ruff format was applied to the
V3 tree, including older format-only files. Final full V3 suite: 2,632 passed
(seed 3145); Ruff lint and full format passed on 202 files, mypy passed on 75
sources, and diff check passed. The format-only diff has no intended runtime
behavior change; no live HA or process-kill test ran in this block.
AST comparison against HEAD found the 16 format-only Python files unchanged
semantically; the remaining Python edits are the documented Sensor and test-gate
changes.

Exact next action after this verified block: finish Layer 0/1 dependency
closure, starting from full-producer admission/accounting and cycle persistence
ownership; keep candidates inactive and historical coverage incomplete. Resolve
Opening names as a separate complete contract slice with actual shipped-locale
rendering, not by assuming an invented fallback string.

## Checkpoint — explicit Opening-name collision regression, 2026-10-19

Planning `9b93c16` remains authoritative/read-only. Three regressions first
failed on committed Topology staging because same-Room explicit names collided
after trim/casefold or Unicode NFC yet were accepted. `stage_topology` now
rejects those duplicates while allowing the same name in distinct Rooms.
Evidence: `testing/TOPOLOGY_STAGING.md`; 18 focused and 2,639 full V3 tests
passed (seed 3145), four targeted Topology mutants killed, Ruff lint and full
format passed on 202 files, mypy on 75 sources and diff check passed. No live
HA or process-kill test ran. The complete effective-name rule remains open for
composed fallback names and explicit/fallback collisions in shipped locales;
do not call Topology staging fully conformant yet.

Next: build the Layer-0/1 cycle persistence admission owner from the existing
state coordinator, queue, accounting inventory and serialized writer. First
record the exact producer/SQL/receipt sequence and failure matrix, then
implement one bounded vertical slice. No intake authority or gap closure until
the full producer inventory and real HA source proof exist.

## Checkpoint — Layer-0 cycle schema at HA bootstrap, 2026-10-19

The startup schema transaction now prepares the existing cycle fact and
commit-marker tables along with continuity and configuration tables. A fresh
startup regression first failed because both cycle tables were absent. Restart
repairs either missing cycle table without changing the one open process gap;
an injected schema failure rolls back table creation and opens no gap. Evidence:
`testing/HA_REAL_BOOTSTRAP.md`. Ten focused startup tests, 2,642 full V3 tests
(seed 3145), three targeted startup mutants, Ruff lint and full format on 202
files, mypy on 75 sources and diff check passed. No live HA restart ran in this
slice. This only prepares storage; no fact was written, no manifest activated,
no intake accepted and no historical gap closed.

Next: implement the bounded loss-free cycle persistence owner connecting
accepted facts, append accounting, retry queue and exact SQLite settlement;
retain explicit failure when overflow/audit/continuity cannot yet be fully
accounted. Do not infer producer completeness or clean shutdown from cycle
table existence.

## Checkpoint — Layer-0/1 cycle owner boundary, 2026-10-19

`testing/LAYER01_CYCLE_OWNER_HANDOFF.md` maps the existing coordinator,
queue, accounting and SQLite responsibilities to the required admission,
transaction and receipt order. It records the failure matrix and three bounded
code blocks. This is a design handoff only: no new runtime behavior or test
result is claimed. The first block must bind every accepted append to one
accounting item before queue handoff and fail closed on admission errors. A
loss-free fact batch cannot authorize watermark advancement, complete intake,
orderly stop or process/global-gap closure. The worktree remains scoped to V3;
planning and V2 were not edited.

## Checkpoint — fact-only loss-free cycle owner, 2026-10-19

Added `storage/loss_free_cycle_owner.py` as one bounded coordinator-side bridge
for already accepted state transitions. It binds each append to one accounting
item before queue admission, requires the full completed append boundary,
refuses overflow or queued loss metadata, and writes the original fact refs
plus marker through the serialized SQLite host. Only matched COMMIT settlement
acknowledges the queue; failed or uncertain writes keep refs for exact replay.
It rejects empty cycles and has no HA/source-generation, event, independent
audit, baseline, watermark, orderly-stop or gap-closure authority. Evidence:
`testing/LOSS_FREE_CYCLE_OWNER.md`; ten focused and 2,652 full V3 tests passed
(seed 3145), three targeted mutants killed, Ruff lint/full format on 205 files,
mypy on 76 sources and diff check passed. No live HA or process-kill test ran.

Next: expand the same owner to events, independent audit and durable loss/
validity/continuity composition. Verify in-flight overflow and crash windows
before any accounted-prefix proof or HA lifecycle wiring. Keep the isolated
HA process gap open and do not infer active configuration from test values.

## Checkpoint — Layer-0 continuity schema at HA bootstrap, 2026-10-19

The startup schema transaction now also prepares clock-gap, stream/global loss,
global closure and baseline-reference tables already implemented in storage.
The fresh-start regression first failed with all six absent. Restart repairs
each individually without closing the open process gap; schema failure still
rolls back. Evidence: `testing/HA_REAL_BOOTSTRAP.md`. Sixteen focused startup
tests and 2,658 full V3 tests passed (seed 3145); five targeted startup
mutants killed, Ruff lint/full format passed on 205 files, mypy on 76 sources
and diff check passed. No live HA restart ran in this slice. No loss, seed,
clock gap or closure row is created by schema preparation.

Next: compose actual accepted audit/loss/continuity obligations and exact
receipts with the fact owner. Do not expose a complete accounting proof or
advance the watermark until every producer and independent obligation is
covered. The active-manifest and fresh-HA-intake prerequisites remain absent.

## Checkpoint — corrected dependency plan, 2026-10-19

The developer confirmed the sequence that finishes Layer 0/1 foundations before
full Layer 2–6 staging. `DEVELOPMENT_PLAN.md` is the current, detailed plan;
the order in `testing/V3_FULL_REVIEW_20261019.md` is superseded. Verified Git
state before this documentation edit: implementation `96f7a12` clean, planning
`9b93c16` clean. This block changes documentation only; it does not rerun the
2,658-test baseline recorded above, run live HA, create an active manifest or
close a gap. Exact next code action: A1, extend the fact-only cycle owner to a
complete admission/obligation inventory with explicit fail-closed producer
authority, first adding a regression for omitted event/audit/empty-cycle work.
Then A2 durable loss/receipt composition, A3 historical coverage and A4 cycle
lifecycle; only afterward B1 real HA Sensor ingress and C1–C3 composition.

## Checkpoint — A1 independent-obligation guard, 2026-10-19

The first A1 correction is in `storage/loss_free_cycle_owner.py`: a fact-only
cycle now refuses seal and dispatch if a separately registered obligation
appears in its shared accounting inventory. The regression failed before the
fix for audit inserted before, between and after fact admissions. Evidence:
`testing/A1_INDEPENDENT_OBLIGATION.md`; 15 focused and 2,663 full V3 tests
passed (seed 3145), five targeted mutants killed, Ruff lint/full format on
205 files, mypy on 76 sources and diff check passed. No live HA, process-kill,
V2 or planning edit occurred. This is only a fail-closed guard: no event or
independent-audit writer, empty-cycle persistence, authenticated complete
producer inventory or intake proof exists yet. Next A1 action: design and
test the accepted event/audit admission path and exact writer obligation,
then handle truly empty cycles. Keep the process gap open.

## Checkpoint — A1 completed-empty-cycle marker, 2026-10-19

The second A1 block extends `storage/loss_free_cycle_owner.py` to commit a
completed cycle with zero new fact appends. One marker `continuity` obligation
is registered before seal and resolved only by exact matched COMMIT; the
zero-fact path has no queue lease. A new success regression first failed on
the old empty-cycle refusal. Lock-before-COMMIT and lost-receipt-after-COMMIT
tests cover exact retry for both zero and one fact. Evidence:
`testing/A1_EMPTY_CYCLE_MARKER.md`; 19 focused and 2,668 full V3 tests passed
(seed 3145), eight targeted mutants killed, Ruff lint/full format on 205 files,
mypy on 76 sources and diff check passed. No live HA, process-kill, V2 or
planning edit occurred. The marker is not a complete intake, producer,
watermark or gap-closure proof. Next A1 action: implement event and audit
admission from genuine producer owners and the complete producer inventory;
keep A2 loss composition and HA activation separate.

## Checkpoint — A1 prepared event-fact batch path, 2026-10-19

`storage/loss_free_cycle_owner.py` now accepts producer-prepared event facts,
registers each append before queue handoff and writes repeated occurrences in
original order with state facts and the cycle marker. A new mixed-cycle
regression failed first because the event method was absent. Wrong type/kind,
ordinal gap, overflow and closed owner fail closed; SQLite lock and
lost-after-COMMIT receipt preserve exact event retry. Evidence:
`testing/A1_EVENT_BATCH.md`; 32 focused and 2,680 full V3 tests passed
(seed 3145), ten targeted mutants killed, Ruff lint/full format on 205 files,
mypy on 76 sources and diff check passed. No HA live, process-kill, V2 or
planning edit. This is storage admission only: no producer-authenticated
event port, family-specific deduplication, independent audit writer, active
inventory or fresh-intake proof exists. Exact next A1 action: bind event
preparation to a genuine active-generation producer owner and account
independent audit with its actual SQL write, without claiming completeness
until the full composed producer inventory is available. Keep gaps open.

## A1 authority dependency audit — 2026-10-19

After the event batch commit, inspected `runtime/state_producers.py`,
`runtime/producer_staging.py` and the owning Layer-0 event/hold/outbox
contracts. The current prepared generation binds only fixed state producers;
there is no event runtime owner, independent audit/outbox writer or active
five-layer manifest from which a complete producer inventory could be
derived. Unit fixtures use structural manifests and cannot establish active
authority. `DEVELOPMENT_PLAN.md` now records the precise gate: continue A2–A4
using fail-closed A1 mechanics, then complete source/inventory authority only
with C3/D1 and real producer owners. This checkpoint changes documentation
only and claims no new runtime or test result. Exact next code action: A2,
compose actual queue-loss and baseline-validity obligations with the cycle
owner and matched SQLite receipts, beginning with an in-flight overflow
regression. Do not close process/global gaps or advance a watermark.

## Checkpoint — CA4-118–126 review and existing-code alignment, 2026-10-19

Planning worktree checked clean/read-only at `bea1204`. The authoritative Layer
0, 2–6 and 8 contracts, CA4-118–126 reviews and registry were reviewed.
`docs/v3/reviews/PEOPLE_MODEL_SPEC_REVIEW_20261019.md` ranks two P1 and four
P2 findings for developer decision: calendar-horizon arithmetic; Layer-6
reachability at recovery response/restart; Layer-2 evidence namespace conflict;
person-classification staging proof; historical/live egress mismatch; and
physical-adapter forgery acceptance. Planning structural checker passed:
8 layers, 149 contracts, 126 issues (0 open), 102 reviewed slices. No
planning file changed.

Existing code now uses `user_response`, `user`/`physical`, `UserActor` and
deterministic `ControlActor`; source shapes require `UserActor` exactly for a
user. HouseFact copying preserves it. The reserved manual-control claim uses
the new name. Sensor staging admits occupancy evidence at room or casa and
reserves household person evidence for the future core producer. The calendar
read binding validates the `calendar.*` domain; the active-now classifier is
unchanged and no §2.9 horizon producer was added. Changed code/tests are
`contracts/fact_sources.py`, `contracts/house_facts.py`,
`runtime/producer_staging.py`, `runtime/sensor_staging.py`,
`runtime/read_binding_inventory.py`, their matching tests and four mutation
runners; documentation is this context, `RESUME_PROMPT.md`,
`DEVELOPMENT_PLAN.md`, the review and `testing/PEOPLE_MODEL_ALIGNMENT.md`.

Regression tests failed before the relevant changes. Final 2,707-test V3
suite passed (seed 3145); Ruff lint/format on 205 files, mypy on 76 sources,
and diff check passed. Targeted mutations killed 20 source, 12 HouseFact, 7 Sensor, 5
read-binding, 23 producer and 3 unchanged calendar-classifier variants.
No live HA, process-kill or deployment test ran. Source shape is not trusted
ingress proof; Person registry, household presence/context, Layer 4–6 behavior
and Layer 8 UI remain dependency-ordered future work in `DEVELOPMENT_PLAN.md`.

Exact next implementation step: continue A2, beginning with an in-flight
overflow regression and matched queue-loss/baseline-validity SQL obligations.
Do not implement the new people/guest producers until the report's relevant
spec decisions are resolved. Keep the process gap open; do not infer producer
completeness or ingress authority from these source types.

## Checkpoint — A2 original queue-attempt SQL composition, 2026-10-19

After clean `ac7dc0b`, planning remained clean/read-only at `bea1204`.
`storage/sqlite_queue_attempt_batch.py` now composes a captured queue lease,
stream bindings and loss metadata, cycle fact/marker write and optional
baseline seeds in one SQLite transaction. It validates original prepared-ref
identity and seed membership, persists global invalidation before dependent
facts, and leaves queue acknowledgement to the matched writer owner. Real
SQLite tests cover overflow while an older worker is held, both success and
pre-COMMIT failure, global marker extension during a write, atomic rollback
of a bad seed, exact replay, and reserve/identity boundaries. New files:
`storage/sqlite_queue_attempt_batch.py`,
`tests/v3/storage/test_sqlite_queue_attempt_batch.py`,
`tests/v3/mutation_sqlite_queue_attempt_batch.py`,
`testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`; this context, resume prompt and
plan also change. Eight focused and 2,715 full V3 tests passed (seed 3145);
four selected mutants killed; Ruff lint/format on 208 files, mypy on 77
sources and diff check passed. No live HA/process-kill/deployment test ran.

A1 remains dependent on real event/audit producers and the active composed
manifest. The A2 compositor does not register accounting obligations, prove
source authority, resolve failed in-flight discarded fact obligations, settle
a host attempt or acknowledge the queue. Exact next step: create an admission
and settlement owner over the original queue attempt and `AccountingInventory`,
first testing a failed or uncertain in-flight write whose fact was discarded.
It must durably declare that loss and resolve its original obligation before
any prefix, gap or watermark proof. Keep the process gap open.

## Checkpoint — A2 multi-cycle and uncertain prior cycle, 2026-10-19

After `7f03104`, the queue-attempt compositor accepts ordered cycle batches
whose flattened prepared references exactly match one lease. A read-only
`probe_cycle_batch` distinguishes exact prior durability from complete absence
and rejects partial/conflicting rows. A follow-up loss transaction atomically
rechecks an uncertain old cycle before writing; when the old batch is absent,
it requires an empty marker and loss coverage for each evicted original fact.
The old fact is never replayed from a detached lease. Changed files: the two
SQLite modules, their storage tests, two mutation runners, the A2 evidence,
plan, this context and resume prompt. Initial regressions failed on the old
single-cycle API and missing probe. Final full V3 suite: 2,723 passed (seed
3145); Ruff lint and touched-file format, mypy on 77 sources and diff check
passed. Selected cycle and compositor mutation suites killed 13 and 8 mutants.
No live HA or process-kill test ran. This block is SQL safety only: it does not
resolve original `AccountingItem` obligations, settle writer attempts or ack
the queue. A1 producer/audit completeness and the active manifest remain open.
Exact next action: connect original fact/loss obligations to this SQL path in
a matched settlement owner; do not grant prefix, watermark or closure proof.

## Checkpoint — A2 pre-dispatch overflow settlement, 2026-10-19

After clean `3fd2f2c`, `storage/overflow_cycle_owner.py` now owns original
fact, loss and continuity identifiers for one completed cycle whose queue
overflows before dispatch. It binds exactly retained leased objects and loss
coverage to `QueueAttemptBatchWrite`, resolves membership only from the matched
successful writer completion, and then acknowledges the original queue attempt.
A failed worker leaves identifiers and queue work pending for exact retry. A
discarded fact's payload reference is released immediately; only order,
instant, binding and accounting identifier remain until settlement. It
refuses independent audit and no-loss paths. The first regression failed on
missing module. New files are that owner, its storage tests and mutation
runner, and `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`; plan and handoff update.
Six focused and 2,729 full V3 tests passed (seed 3145); Ruff lint and touched
format, mypy on 78 sources, diff check and six selected mutants passed. No
live HA or process-kill test ran. This is not a complete A2 owner: multiple
cycles, later in-flight eviction and uncertain prior COMMIT still need a
matched accounting coordinator. Pending accounting identifiers still grow
until settlement; bounded coordinator memory is not yet proven. A1 active
producers, independent audits and
complete intake remain unavailable; no prefix/watermark/closure proof issued.
Exact next action: compose the old-cycle probe with original fact obligation
dispositions in a wider owner, covering both exact and absent old results.

## Checkpoint — A2 post-COMMIT lost receipt replay, 2026-10-19

After `c173c49`, a real SQLite regression injects a lost receipt after
successful COMMIT. The host reports uncertain; the owner retains the original
accounting obligations and queue marker. Explicit retry replays the same SQL
as a no-op, then matched settlement resolves the obligations and acknowledges
the queue. Global epoch and cycle marker remain single rows. Changed files:
`tests/v3/storage/test_overflow_cycle_owner.py`, the A2 overflow evidence,
this context and resume prompt. Seven focused and 2,730 full V3 tests passed
(seed 3145); Ruff lint/format, mypy on 78 sources and diff check passed. Six
selected owner mutants remain killed. No live HA/process-kill test ran. This
does not handle later in-flight eviction or multi-cycle settlement. Exact next
action remains a wider coordinator combining prior-cycle SQL probe with the
original fact dispositions for exact and absent old writes.

## Checkpoint — A2 in-flight old-fact reconciliation, 2026-10-19

After clean `732341e`, `storage/inflight_eviction_owner.py` now connects the
two-cycle held-writer scenario to original accounting obligations. It probes
exact versus absent first-cycle durability after a failed/uncertain receipt,
rechecks that result atomically with the follow-up stream loss and cycle SQL,
and resolves each original fact as written or loss-declared only after matched
COMMIT. Old success retains the newer loss marker; old absence writes an empty
old cycle marker. Partial old eviction and independent audit fail closed.
Changed files: the new owner, storage test and mutation runner,
`testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`, plan, this context and resume
prompt. Initial regression failed at import. Seven focused and 2,737 full V3
tests passed (seed 3145); Ruff lint/touched format, mypy on 79 sources, diff
check and seven selected mutants passed. A cancelled probe wait resumes the
same shielded worker completion rather than orphaning the host. No live HA or
process-kill test ran.
This owner covers only two fact-only cycles, full first-cycle eviction after
old failure, stream loss and one follow-up attempt. Global loss, partial old
batch, later cycles, uncertain follow-up retry, baseline/audit composition
and bounded metadata remain; no active producer, watermark or gap authority.
Exact next step: generalize the owner through those A2 branches, retaining
the old probe and exact accounting membership in each retry path.

## Checkpoint — A2 uncertain follow-up receipt, 2026-10-19

After `80ade09`, the two-cycle owner now recovers a failed follow-up receipt by probing the original composed stream-loss batch. Complete absence replays with the original old-cycle guard; exact durability is rechecked inside a read-only accounting callback before acknowledging the same fact and loss references. A changed or partial batch fails closed. Real SQLite regression covers before-COMMIT failure and after-COMMIT lost receipt, plus missing loss row; full V3: 2,740 passed, mypy: 79 sources, Ruff checks and 19 selected mutants passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next: partial old eviction, global loss and wider cycle ownership, then baseline/audit composition. No live HA authority or coverage closure is claimed.

## Checkpoint — A2 partial old-cycle eviction, 2026-10-19

The two-cycle owner now keeps retained old facts in the follow-up lease after a failed old receipt. When the old full batch is absent it writes the retained subset with the original marker and declares only discarded old facts lost; when exact it rechecks the full original and skips rewriting the subset. The follow-up probe excludes already-durable old rows when classifying its own uncertain receipt. Six real SQLite old/follow-up combinations and direct compositor tests pass; full V3: 2,747 passed, mypy: 79 sources, Ruff and 21 selected owner/queue mutants passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next: global overflow and wider cycle ownership, then baseline/audit composition. The prior full-old-eviction restriction is superseded; active producer and coverage authority remain open.

## Checkpoint — A2 in-flight global loss, 2026-10-20

The two-cycle owner now composes a caller-assigned stable global epoch id with its follow-up batch. A read-only uncertain-receipt probe verifies all cycle rows and the exact epoch tuple, and rejects conflicting durable global metadata. Four real SQLite old/follow-up COMMIT combinations exercise oversized loss followed by eviction of the old in-flight fact. Direct SQL probe rejects an altered epoch. Full V3: 2,752 passed, mypy: 79 sources, Ruff and 24 selected owner/queue mutants passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next: wider cycle ownership, independent audit/baseline composition and bounded metadata. The prior stream-only owner restriction is superseded. No active producer, historical coverage or gap closure authority is claimed.

## Checkpoint — A2 inline audit event accounting, 2026-10-20

`OverflowCycleOwner` now accepts explicit append-positioned audit event facts and registers their original audit obligations before queue admission. The same composed SQL writes a loss declaration if that event is evicted, plus retained facts and the cycle marker; only matched settlement resolves the audit. A state fact is rejected as audit. Full V3: 2,754 passed, mypy: 79 sources, Ruff and eight selected owner mutants passed. See `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. Audit construction, append-once identities, omitted independent audits, producer authority and broader cycle ownership remain open.

## Checkpoint — A2 baseline seed receipt probe, 2026-10-20

`probe_queue_batch` now verifies seed references together with the exact cycle rows and current global invalidation. A missing seed after fact COMMIT is partial; a changed epoch fails closed. `QueueAttemptBatchWrite` rejects duplicate seeds for one state key, because only the latest reference is durably represented. Direct SQLite tests: absent/exact, deleted seed and stale epoch; full V3: 2,756 passed, mypy: 79 sources, Ruff and 15 selected queue mutants passed. See `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. This does not grant fresh producer assertion authority. Next: wider cycle ownership and baseline admission/accounting composition.

## Checkpoint — A2 multiple cycles behind one in-flight write, 2026-10-20

`InFlightEvictionOwner` now admits multiple sealed subsequent fact-only cycles while its original first-cycle worker runs or before the follow-up dispatch. It composes a marker and retained subset for each cycle into one exact lease transaction; empty intermediate cycles still receive durable markers and accounting settlement. Real SQLite tests exercise three and five total cycles with follow-up failure before COMMIT or receipt loss after COMMIT. Full V3: 2,760 passed, mypy: 79 sources, Ruff and 15 selected owner mutants passed. Admission after an uncertain follow-up is explicitly refused until its original attempt is reconciled. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. This is still a narrow owner; no active intake or complete A2 claim.

## Checkpoint — A2 exact predecessor proof inside later batch, 2026-10-20

The user approved completing A2 to the Layer 0 specification, including continued
admission during uncertain writes and bounded accounting metadata. A first SQL
primitive is implemented: `QueueAttemptBatchWrite.committed_prior` accepts older
original refs still present in a later queue lease, proves the prior whole batch
exact within the later transaction, and writes only newly leased cycle facts.
An absent predecessor aborts without later rows. Direct SQLite and generated
cycle/ref tests first failed on the missing API. Full V3: 2,763 passed (seed
3145); mypy 79 sources; Ruff and 16 selected queue mutants passed. See
`testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. No live HA/process-kill test ran.
This primitive does not itself permit admission after the uncertain follow-up:
the current in-flight owner still blocks it, and inventory metadata remains
unbounded during long storage outages. Exact next action: add a failing owner
regression for later admission through an uncertain follow-up; refactor owner
to separate the frozen attempted cohort from new admissions and settle both
without acknowledging newer loss markers. Then complete bounded pending
accounting, baseline/audit ownership and remaining A2 retry paths. Keep A1
producer authority and historical completeness separate.

## Checkpoint — A2 admission across an active or uncertain follow-up, 2026-10-20

`InFlightEvictionOwner` now freezes attempted fact/marker/loss counts at
dispatch and accepts later sealed fact-only cycles while that worker is active
or after its failed/uncertain receipt. An absent batch is recomposed with the
later cohort; an exact batch is proved atomically by `committed_prior` before
writing only the later cycles. A successful receipt with later admission
settles just its original membership and retains the later cohort. The
regression first failed at the old admission guard. Real SQLite cases cover
three/five preceding cycles, later admission during/after the worker,
pre-COMMIT failure, lost receipt after COMMIT and matched success. Full V3:
2,775 passed (seed 3145); mypy 79 sources, Ruff and 16 selected owner mutants
passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. No live HA/process-kill
test ran. Owner still finalizes after a successful write with no later work;
bounded metadata, arbitrary retry chains, independent audits and baseline
admission remain. Exact next action: make the owner reusable for subsequent
cycles after a clean success and test no-overflow late admission, then address
bounded pending accounting. Keep A1 producer authority separate.

## Checkpoint — A2 cycle-only uncertain receipt probe, 2026-10-20

`probe_queue_batch` now classifies cycle-only batches using exact fact and
marker rows, without requiring loss or baseline metadata. A partial marker/
fact pair still fails closed. `committed_prior` also accepts a loss-free
predecessor now that the batch itself is probeable. The direct SQLite
regression failed first at the old metadata guard. Full V3: 2,777 passed
(seed 3145); mypy 79 sources, Ruff and 17 selected queue mutants passed.
See `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`; no live HA/process-kill test.
Exact next action: reusable owner after a clean success, including a later
loss-free cycle and an uncertain ordinary write, then bounded pending
accounting and baseline/audit ownership. Planning remains read-only at
`bea1204`. Do not claim A2 complete yet.

## Checkpoint — A2 reusable ordinary cycle owner, 2026-10-20

The in-flight owner now clears settled cycle records after a successful write
with no later cohort, keeps the last cycle id as the ordering boundary, and
accepts further ordinary cycles without overflow. It recovers a lost ordinary
receipt through the cycle-only batch probe. If a new no-loss cycle arrived
during a successful earlier write, its exact-predecessor transaction no longer
requires the old already-acknowledged loss marker in the queue. Both new
regressions failed first at the old loss gate and stale coverage demand.
Full V3: 2,780 passed (seed 3145); mypy 79 sources, Ruff and 18 selected owner
mutants passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. No live HA,
process-kill or deployment test ran. Exact next action: prove bounded memory
for unresolved accounting during prolonged outage, then complete independent
audit and baseline admission/settlement and wider A2 integration. Do not
grant A1 active producer or historical completeness authority.

## Checkpoint — A2 in-flight audit event accounting, 2026-10-20

`InFlightEvictionOwner` now admits explicitly marked audit event facts in both
its first and later cycles, registers an independent `audit` obligation before
queue admission, and resolves it as written or loss-declared only with matched
SQLite settlement. A state fact is rejected as audit. Real SQLite old-batch
absent/exact and later-audit cases, plus generated one-to-five event append
counts, first failed on the missing audit API. Full V3: 2,785 passed (seed
3145); mypy 79 sources, Ruff and 20 selected owner mutants passed. See
`testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. No live HA/process-kill test.
This is storage accounting, not audit producer construction or complete A1
inventory authority. Exact next action: implement bounded pending accounting
and cycle-boundary retention under prolonged outage, then baseline
admission/settlement. Keep A2 open until these are verified.

## Checkpoint — A2 baseline seed in one overflow cycle, 2026-10-20

`OverflowCycleOwner` now accepts a caller-validated seed tied to the exact
retained state fact and current global invalidation, removes it when that
fact is discarded or invalidation advances, and writes remaining seeds in
the same SQLite batch as global loss, facts and cycle marker. A missing or
foreign reference is rejected. Direct SQLite retained/discarded and generated
seed-length tests first failed on the missing API. Full V3: 2,789 passed
(seed 3145); mypy 79 sources, Ruff and 11 selected owner mutants passed.
See `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. No live HA/process-kill test.
This does not prove producer freshness or complete intake and does not yet
compose seeds in the long-lived in-flight owner. Exact next action: finish
bounded pending accounting/continuity retention under long outage, then
extend baseline seed composition across in-flight retries. A2 remains open.

## Checkpoint — A2 compact forgotten accounting primitive, 2026-10-20

`AccountingInventory` now releases an evicted fact/audit object while its
sequence remains pending. A matched trusted SQL callback may later resolve
only missing pending sequences through an exact `forgotten_through` boundary
as loss-declared; explicit retained items stay pending. The inventory keeps
exact accounted intervals for `ranges`, orderly drain and retirement. It
refuses to forget an active writer item. A 10,000-discard test first failed
on the missing API; generated interleaving, callback mismatch/rollback and
active-writer regressions pass. Full V3: 2,793 passed (seed 3145); mypy 79
sources, Ruff and nine selected inventory mutants passed. See
`testing/A2_COMPACT_PENDING_ACCOUNTING.md`. No live HA/process-kill test.
This is not yet bounded A2: owners still retain one record and often one
loss item per discarded admission, and continuity cycle markers are not
inside the bounded queue. Exact next action: connect actual queue evictions
to forgotten-prefix proof, coalesce pending loss obligations, then add
bounded cycle-boundary retention. Baseline composition must also be extended
to in-flight retries before closing A2. A1 source completeness remains
separate.

## Checkpoint — A2 single-cycle owner compaction, 2026-10-20

`OverflowCycleOwner` now forgets an accounting item only after its actual
queue eviction, removes that fact record, aggregates lost bounds per stream
and coalesces loss obligations. Exact matched SQL receipt includes the
forgotten boundary. Append accounting retains a count rather than every
ordinal. The 1,000-append stress regression first failed on unbounded owner
records; full V3 2,795 passed (seed 3145), mypy 79 sources, Ruff and 12
selected overflow owner mutants passed. See
`testing/A2_COMPACT_PENDING_ACCOUNTING.md`. A2 remains open: apply this to
the long-lived in-flight owner, account cycle boundaries within the 32 MiB
queue budget, then compose baseline seeds through in-flight retries. No A1
source completeness or live HA authority is claimed.

## Checkpoint — A2 in-flight unattempted compaction, 2026-10-20

The long-lived owner now drops next-cycle fact records after actual eviction
while the old writer is active, keeping an accepted-position count and exact
forgotten-prefix receipt. It coalesces repeated loss obligations within the
unattempted cohort. The 1,000-append held-writer regression first failed on
retained records and now persists the global epoch plus retained facts.
Full V3 2,796 passed (seed 3145); mypy 79 sources and 22 selected owner
mutants passed. See `testing/A2_COMPACT_PENDING_ACCOUNTING.md`. A2 remains
open: attempted cohorts and late loss across uncertain follow-ups still need
bounded reconciliation, cycle markers need the shared queue budget, and
in-flight baseline seeds are absent. No A1 completeness authority.

## Checkpoint — A2 settled follow-up with late loss, 2026-10-20

After a successful follow-up with later cycles already admitted,
`InFlightEvictionOwner` now drops the confirmed fact records and carries
only the later loss bounds forward. A held-worker regression covers both a
later loss-free cycle and a later cycle that discards one of two state
transitions. The earlier SQL callback keeps its frozen forgotten membership;
the later callback accounts the new loss. Full V3 2,797 passed (seed 3145),
mypy 79 sources and 24 selected owner mutants passed. See
`testing/A2_COMPACT_PENDING_ACCOUNTING.md`. A2 remains open for repeated
uncertain cohorts, bounded cycle markers and in-flight baseline seeds.

## Checkpoint — planning specification sync and implemented extension boundaries, 2026-10-20

The planning branch at `84f5263` was copied exactly for `docs/specs/v3/`,
`docs/v3_backlog.md`, `docs/v3_architecture_recap.md`, and
`scripts/check_v3_specs.py` in the separate `cdbfb59` documentation commit.
The structural validator reports nine layers, 165 mapped contracts and 132
CA4 issues with zero open; the full V3 suite passed with 2,797 tests after
that copy. No planning specification was edited locally.

The next code slice aligns the implemented Layer-0/L2 boundary with CA4-127
and CA4-129: `FactSourceKind` uses fact-only `extension` rather than the
retired plugin kind; producer staging reserves `ext.*`, restricts an extension
owner to its exact `ext.<id>.*` namespace, and retains the existing exact
static-state duplicate rule. The generation layer vocabulary remains
`layer2`–`layer6`, because Layer 7 has no generation of its own. See
`testing/SPEC_SYNC_EXTENSION_NAMESPACE.md` for decision-table, boundary,
MC/DC, generated and mutation evidence. The full suite passed with 2,816
tests at seed 3145, mypy passed on 79 sources, and both source/staging
mutation runners passed, including four new mutants. Ruff lint and touched-file
format passed after correcting the initial formatting check; the spec
validator and diff check passed too.

This code adds validation only to candidate composition, outside the per-fact
path. No runtime latency benchmark or live HA measurement was made. A2 is
still open for repeated uncertain cohorts, bounded cycle markers and
in-flight baseline seeds; A1 producer completeness remains separate. Continue
from those A2 obligations after the code sync commit. No push, merge or live
deployment.

## Checkpoint — A2 linear backlog composition, 2026-10-20

`InFlightEvictionOwner` now groups retained facts once per follow-up batch,
instead of scanning every fact for every cycle marker. A 100-next-cycle real
SQLite regression verifies exact fact and marker rows, queue acknowledgement
and accounting. Cycle sealing uses the current cycle's saved fact instant,
instead of rescanning the whole retained backlog; the queue already rejects
different instants within one cycle. The same grouping serves normal and
extended exact follow-ups. The isolated 1,000-cycle Python grouping probe
fell from 57.486 ms to 0.270 ms (30 repetitions); it is not a full HA latency
measurement. See `testing/A2_BATCH_COMPOSITION_PERFORMANCE.md` for scope and
five-method evidence. Full V3: 2,819 passed with seed 3145; mypy 79 sources,
Ruff, diff check and 26 selected owner mutants passed. A2 still needs bounded
repeated uncertain cohorts, continuity markers charged to the shared 32 MiB
budget and in-flight baseline seed composition. A1 completeness and live HA
performance remain unproven. No push, merge or deployment.

## Checkpoint — A2 indexed staged binding lookup, 2026-10-20

`InFlightEvictionOwner` now indexes its validated staged loss bindings once
and resolves each admitted fact by `(kind, fact_type, Location)` in expected
constant time. This removes its linear per-fact binding scan, matching the
queue's existing key. The 256-stream regression bounds equality comparisons
for the last and an absent stream; the linear-scan mutant is killed. Full V3:
2,820 passed at seed 3145; mypy 79 sources, Ruff, diff check and 27 selected
owner mutants passed. See `testing/A2_BATCH_COMPOSITION_PERFORMANCE.md`.
Continue A2 with bounded repeated uncertain cohorts, continuity markers in
the shared 32 MiB queue and in-flight baseline seed composition. No live HA
latency claim, push, merge or deployment.

## Checkpoint — A2 repeated absent follow-up compaction, 2026-10-20

After an uncertain follow-up is proved completely absent by the serialized
SQLite probe, `InFlightEvictionOwner` now releases its attempted facts that
later queue overflow discarded, but only after checking the current loss
marker coverage. It keeps compact per-stream loss bounds and a frozen
`forgotten_through` accounting boundary for the next atomic write. The new
real SQLite regression fails before the fix at two/three retained records
after two failed follow-ups and passes with one retained record at each step;
the final transaction persists four markers and settles all obligations.
See `testing/A2_REPEAT_UNCERTAIN_COMPACTION.md` for five-method evidence.
Full V3: 2,822 passed, seed 3145; mypy 79 sources, Ruff, diff check and
28 selected owner mutants passed. A2 remains open for cycle-marker queue
budgeting, durable proof compaction across repeated exact predecessors and
in-flight baseline seeds. No live HA/process-kill authority, push or merge.

## Checkpoint — A2 in-flight baseline seed retries, 2026-10-20

`InFlightEvictionOwner` now binds caller-validated recovery seeds to their
original retained state facts, composes them with normal or extended queue
batches, and releases invalidated/discarded or settled seed references.
`probe_queue_batch` classifies a fully absent seeded opening as absent even
when its expected global epoch is not yet durable; partial/exact batches
still reject stale epochs. The latest epoch is read once per seeded probe.
The before-COMMIT failure regression and direct SQLite probe pass; see
`testing/A2_INFLIGHT_BASELINE_SEEDS.md`. Focused tests: 77 passed. Full V3:
2,824 passed at seed 3145. Mypy: 79 files. Ruff lint/format passed with
`ruff-v3.toml`; selected mutation runners killed 29 owner and 18 compositor
mutants. Next: test extended exact seed follow-ups, then bound continuity
markers in the shared 32 MiB queue and compact repeated exact-predecessor
proof. A2 remains open. No live HA performance claim, push or merge.

## Checkpoint — A2 exact seeded predecessor, 2026-10-20

A real SQLite regression now proves an already-committed seeded follow-up
after its receipt is lost, then writes a later cycle with another state key
and seed. The exact predecessor is not rewritten; both validity rows remain
durable. The new mutation that includes the prior seed in the extended batch
is killed. See `testing/A2_INFLIGHT_BASELINE_SEEDS.md`. Full V3: 2,825 passed
at seed 3145; mypy 79 files, Ruff lint/format, diff check and 30 selected
owner mutants passed. Next: shared-budget continuity markers and long exact
predecessor proof-chain cost. A2 remains open. No push or merge.

## Checkpoint — A2 linear committed predecessor membership, 2026-10-20

`QueueAttemptBatchWrite` now indexes predecessor fact object identities once
before checking a later lease, replacing one linear predecessor scan per
leased fact. A 1,024-prior/one-new regression verifies accepted original
references and rejection when the new fact is omitted. See
`testing/A2_PREDECESSOR_MEMBERSHIP_COST.md` for five-method evidence. Full V3:
2,826 passed at seed 3145; mypy 79 files, Ruff lint/format, diff check and
18 selected compositor mutants passed. This removes one quadratic hot spot;
unbounded recursive exact-predecessor proofs and cycle-marker accounting in
the 32 MiB shared budget still need work. No live HA speed claim, push or
merge.

## Checkpoint — A2 matched predecessor compaction, 2026-10-20

After a matched follow-up commits while a later cycle is pending,
`InFlightEvictionOwner` now advances its accounted prefix, removes the
settled predecessor batch and leaves only later fact, seed, loss and cycle
obligations. A real SQLite test holds ten successive follow-ups and verifies
one pending cycle/fact after each settlement plus twelve final durable
markers. Existing late-loss test initially failed on the retained predecessor
and now passes. See `testing/A2_SETTLED_PREDECESSOR_COMPACTION.md`. Full V3:
2,827 passed at seed 3145; mypy 79 files, Ruff lint/format, diff check and
30 selected owner mutants passed. Still open: shared 32 MiB charge for cycle
markers and bounds under repeated unresolved uncertain receipts. No live HA
latency claim, push or merge.

## A2 specification recheck — individual continuity boundaries, 2026-10-20

The proposed extra choice to discard an entire undurable cycle when one
continuity boundary is evicted was unnecessary. Layer 0 §4.6 already requires
the shared queue to charge canonical bytes for facts and continuity metadata,
retain boundaries through ordinary overflow, then discard the oldest remaining
individual items, including boundaries if necessary, in the exceptional global
epoch. Layer 0 §4.2 and §4.6 separately retain atomic `CycleCommitMarker` writes
with the facts actually written for each cycle; no partial successful cycle
may be reported. The existing pure overflow planner and its protected-boundary
test implement the individual-order rule, but `FactRetryQueue` remains a
fact-only container and does not yet admit or charge real continuity metadata.
Five focused planner tests passed at seed 3145. Next: connect real continuity
boundary ownership and canonical byte charging to the one queue, preserving
the existing individual FIFO/global-loss policy and atomic cycle writes.
No planning specification was edited; no product decision is pending here.

## A2 code/spec audit — 2026-10-20

Rechecked the clean implementation worktree against planning Layer 0 §§4.2,
4.4 and 4.6 at `84f5263`. The pure overflow planner preserves individual
continuity-boundary ordering; no conflicting policy choice was found in the
reviewed fact/loss SQL and exact-receipt paths. The concrete `FactRetryQueue`
still accepts only `PreparedPendingFact` and charges facts plus loss metadata,
while cycle owners create `CycleCommitMarker` outside that shared capacity.
Consequently A2 cannot yet claim the specified 32 MiB budget, protected
ordinary boundary retention, or exceptional FIFO boundary eviction. Repeated
unresolved uncertain receipts also retain recursive predecessor proofs, so a
bounded long-outage owner remains unproved. The focused runtime/storage A2 suite
passed: 201 tests. No source or planning spec was changed. Next action: admit
and charge real continuity boundaries in the shared queue, then prove its
ordinary/global overflow and atomic cycle settlement under held/failed writes.

## Checkpoint — A2 iterative exact-predecessor proof, 2026-10-20

On clean branch `feat/v3-implementation` at `059fe00`, with planning clean at
`84f5263`, rechecked Layer 0 §§4.2/4.4/4.6 and its registry closure. A long
uncertain-receipt chain no longer recursively validates or probes predecessor
batches; exact proof remains oldest-first and a reference cycle fails closed.
The 90-cycle regression failed on prior code with `RecursionError` and passes
after the fix. See `testing/A2_ITERATIVE_PREDECESSOR_PROOF.md`. Full V3:
2,830 passed at seed 3145 with `pytest-v3.ini`; mypy 79 sources, Ruff and
19 selected compositor mutants passed. Changed SQL compositor, tests,
mutation runner and handoff/evidence only. Next: admit and charge individual
continuity boundaries in the shared retry queue, preserving ordinary
protection, exceptional oldest-item eviction and atomic cycle writes; then
bound repeated unresolved proof-chain memory. A2 remains open. No push,
merge or deployment.

## Checkpoint — A2 canonical cycle boundary preparation, 2026-10-20

At implementation HEAD `2c77a8a`, with clean planning HEAD `84f5263`,
rechecked Layer 0 §§4.2/4.4/4.6 and `L0-RETRY-QUEUE` dependencies before this
block. A prepared marker now carries its real canonical bytes, internal
post-fact queue position and conservative cycle-start loss instant into the
existing protected-boundary overflow planner. See
`testing/A2_CANONICAL_CYCLE_BOUNDARY.md`. Full V3: 2,837 passed at seed 3145;
mypy 80 source files, Ruff and four selected mutants passed. This block does
not yet place the marker in `FactRetryQueue` or bind its receipt to SQL.
Next: admit the marker into the single shared byte budget, including in-flight
and exceptional-global cases, then connect owner settlement without reporting
a partial successful cycle. A2 remains open. No push, merge or deployment.

## Checkpoint — A2 shared cycle-boundary queue, 2026-10-20

At implementation HEAD `e2666f0`, with planning Layer 0 §§4.2/4.4/4.6 and
`L0-RETRY-QUEUE` dependencies checked, `FactRetryQueue` now admits and charges
real prepared cycle markers in the same capacity as facts and loss metadata.
Ordered leases, matched acknowledgement, in-flight detachment, ordinary
protection, exceptional oldest-individual eviction and closure guards are
covered in `testing/A2_SHARED_BOUNDARY_QUEUE.md`. Full V3: 2,847 passed at
seed 3145; mypy 80 sources, Ruff, diff check and 20 selected queue mutants
passed. Next: bind these marker leases to atomic matched SQL writes and exact
receipts in the owner; then bound unresolved proof-chain memory. A2 remains
open. No push, merge or deployment.

## Checkpoint — A2 leased boundary SQL matching, 2026-10-20

At clean implementation HEAD `ea04950`, planning HEAD `969d4a3` (review-only
change to the same Layer 0 §§4.2/4.4/4.6 contract), the compositor now
requires an original leased marker in its own cycle batch or an exact
committed predecessor. Real SQLite tests cover marker-only commit, missing
and equal-copy rejection, and proven prior durability. See
`testing/A2_LEASED_BOUNDARY_SQL_MATCH.md`. Full V3: 2,849 passed at seed 3145;
mypy 80 sources, Ruff, diff check and 20 selected compositor mutants passed.
Next: connect owner marker admission and matched accounting settlement, then
bound repeated unresolved proof-chain memory. A2 remains open. No push,
merge or deployment.

## Checkpoint — A2 lost boundary accounting, 2026-10-20

At clean implementation HEAD `331b5e2`, planning Layer 0 §§4.4/4.6 at
`969d4a3` confirms that an individual continuity boundary may be lost in
exceptional global overflow. `AccountingInventory` now permits that original
continuity obligation to resolve as `loss_declared`; the distinct loss-marker
obligation must still resolve as written. A real SQLite matched receipt and
orderly-drain rejection are in `testing/A2_LOST_BOUNDARY_ACCOUNTING.md`.
Full V3: 2,850 passed at seed 3145; mypy 80 sources, Ruff, diff check and
one selected inventory mutant passed. Next: make an owner admit charged cycle
markers, compose retained markers and global-loss declarations in SQL, and
settle each original obligation only on a matched receipt. A2 remains open.
No push, merge or deployment.

## Checkpoint — A2 charged marker in single-cycle overflow owner, 2026-10-20

At implementation HEAD `1188800`, planning Layer 0 §§4.2/4.4/4.6 at
`969d4a3` remains authoritative. `OverflowCycleOwner` now charges and leases
its completed cycle marker. Retained facts and marker are written atomically;
if global overflow discards the marker, only its loss declaration is written
and the continuity obligation settles as `loss_declared` on the matched
receipt. The overflow index separates cycle time from the later loss end.
See `testing/A2_OVERFLOW_OWNER_CHARGED_MARKER.md`. Full V3: 2,850 passed at
seed 3145; mypy 80 sources, Ruff, diff check, 14 selected owner mutants,
13 overflow mutants and four marker mutants passed. Next: bring other cycle
owners onto charged marker admission/settlement, then bound unresolved
predecessor-chain memory. A2 remains open. No push, merge or deployment.

## Checkpoint — A2 charged marker in loss-free owner, 2026-10-20

At clean implementation HEAD `b222f34`, planning Layer 0 §§4.2/4.4/4.6 at
`969d4a3` remains authoritative. `LossFreeCycleOwner` now charges and leases
the completed marker even for an empty cycle, refuses loss-free success if
that boundary overflows, and acknowledges only after the matched SQLite
receipt. See `testing/A2_LOSS_FREE_OWNER_CHARGED_MARKER.md`. Full V3: 2,851
passed at seed 3145; mypy 80 sources, Ruff, diff check and 11 selected owner
mutants passed. Next: move multi-cycle in-flight owner marker admissions and
receipts into the shared queue, then bound unresolved predecessor-chain
memory. A2 remains open. No push, merge or deployment.

## Checkpoint — A2 absent evicted predecessor boundary, 2026-10-20

At clean implementation HEAD `b5c65d7`, planning HEAD `f4a5155` changed
only an audit README; Layer 0 §§4.2/4.4/4.6 remains authoritative. A trial
of immediate in-flight owner marker admission exposed the missing absent
predecessor SQL shape and was reverted before this verified block. The
compositor now accepts a prior cycle without a durable marker only with its
original lost prepared boundary and global loss covering the full cycle
interval; an equal copy is rejected. See
`testing/A2_ABSENT_EVICTED_PRIOR_BOUNDARY.md`. Full V3: 2,852 passed at seed
3145; mypy 80 sources, Ruff, diff check and 21 selected compositor mutants
passed. Next: integrate marker admission and lost-marker accounting in the
multi-cycle in-flight owner, including attempted versus later cohorts. A2
remains open. No push, merge or deployment.

## Checkpoint — A2 in-flight charged boundaries, 2026-10-20

At implementation HEAD `8a53091` before this block, the planning worktree was
clean at `4b70938`; its intervening changes touched audit records, not the
authoritative Layer 0 §§4.2/4.4/4.6 contract. `InFlightEvictionOwner` now
charges, leases and matches each original completed marker in the shared
queue. Exceptional global overflow can discard it, with a cycle-wide loss
proof and a `loss_declared` continuity outcome on the matched receipt. The
old in-flight write, uncertain follow-up and later completed cohorts remain
separately accounted. See `testing/A2_INFLIGHT_CHARGED_BOUNDARIES.md`.
Full V3: 2,852 passed at seed 3145; mypy 80 sources, Ruff, diff check and
32 selected owner mutants passed. Next: bound repeated unresolved exact
predecessor proof-chain memory, then audit A2 completeness against Layer 0.
A2 remains open. No push, merge or deployment.

## Checkpoint — A2 uncertain exact-prefix settlement, 2026-10-20

At clean implementation HEAD `15de699`, planning was clean at `4b70938` and
Layer 0 §§4.2/4.4/4.6 plus the retry-queue dependency closure were reread.
An exact uncertain follow-up with a later completed cycle now settles and
acknowledges its proved prefix before the later cycle's separate write. The
owner drops the previous chain instead of retaining `committed_prior`; late
loss metadata stays pending until its own durable write. Original forgotten
membership is frozen at dispatch. See `testing/A2_UNCERTAIN_PREFIX_SETTLEMENT.md`.
Full V3: 2,854 passed at seed 3145; mypy 80 sources, Ruff, diff check and
33 selected owner mutants passed. Next: audit A2 owners, SQL and queue paths
against Layer 0 acceptance, then close A2 only if no required gap remains.
No push, merge or deployment.

## Checkpoint — A2 contract audit, 2026-10-20

At clean implementation HEAD `1e5fba5` and clean planning HEAD `4b70938`,
reviewed the A2 queue, SQL, owner, accounting and baseline mechanisms against
Layer 0 §§4.2/4.4/4.6 and the registry dependency closure. No concrete
mismatch was found in the implemented A2 paths. The A2 mechanism is ready as
a dependency for A3; live health-snapshot/HA cycle wiring and orderly stop
remain A4, and the historical reader/watermark remains A3. The planning
finding `F-L0-06` about hold-audit acknowledgement versus durably declared
loss remains unresolved and must be settled before A3 makes its watermark
rule definitive. See `testing/A2_CONTRACT_AUDIT.md`. This audit changed only
documentation; it did not rerun tests or claim live HA performance. No push,
merge or deployment. Next: start A3 from its authoritative contract closure,
keeping `F-L0-06` visible.

## Checkpoint — F-L0-06 specification resolution, 2026-10-20

The planning worktree is clean at `e92234c`: Layer 0 §6.4/§13 now explicitly
accepts a valid discarded hold-audit fact as a resolved queue obligation only
after its `queue_overflow` loss boundary is durably acknowledged. Its audit
coverage stays incomplete; an invalid audit value rejected before queue
admission still blocks continuity. The planning impact/scenario record is
`docs/specs/v3/reviews/resolutions/F-L0-06.md`. This agrees with the existing
A2 fact/loss accounting; no implementation source changed. The previous full
V3 run (2,854 passed, seed 3145), mypy, Ruff and 33 selected owner mutants
belong to the prior code block; no runtime test was rerun for this documentation
update. Next: read the current A3 owning spec and dependency closure, then
implement and verify its first bounded block. No push, merge or deployment.

## Checkpoint — A2 critical review and mechanism closure, 2026-10-20

At clean implementation `f9f7ad7` and planning `e92234c`, reviewed queue,
cycle owners, SQL and accounting against Layer 0 §§4.2/4.4/4.6 and the
corrected hold-audit rule. No concrete A2 mechanism defect was found. The
full V3 suite passed: 2,854 tests with seed 3145. See
`testing/A2_CRITICAL_REVIEW_20261020.md` for risks and scope. A2 closes as
the storage mechanism dependency for A3. HA cycle orchestration,
health-snapshot publication and orderly stop remain A1/A4 work; historical
reads and the recurring watermark owner remain A3. This review changed no
source and ran no new mutants, HA test or hardware benchmark. Next: first A3
bounded block from current Layer 0 §4.4 and dependencies. No push or merge.

## Checkpoint — A3 matched continuity watermark owner, 2026-10-21

At clean parent `a95f055`, planning was clean at `e92234c` and Layer 0 §4.4,
§4.6, §13 plus state-history/retention dependencies were reread. The new
`storage/continuity_watermark_owner.py` composes a complete accepted prefix
with the existing monotonic SQLite watermark and serialized writer. It keeps
the exact barrier through uncertain COMMIT, blocks newer ticks until retry,
and retires accounted identifiers only after the matched receipt. An empty
period advances; pending audit/loss and failed audit-construction blockers do
not. See `testing/A3_WATERMARK_OWNER.md`. Full V3: 2,864 passed (seed 3145);
mypy 81 sources, Ruff lint/format and 4 selected owner mutants passed.
The caller still owns the 60-second schedule and complete producer inventory;
this block is not a historical reader or complete A3. Next: implement the
bounded durable historical read with independent retention and typed
observation coverage, using current Layer 0 §§4.0–4.4/4.6 and their registry
closure. No push, merge or deployment.

## Checkpoint — A3 ordinary stream queue-loss read, 2026-10-21

At clean implementation parent `bd8a1b0` and clean planning `e92234c`,
rechecked Layer 0 §§4.0, 4.4, 4.6 and the registry closure. New
`storage/read_stream_queue_losses.py` reads only declared required stream
bindings and their durable ordinary overflow intervals inside one SQLite
transaction. It validates the exact durable stream identity, treats pending
boundaries and malformed metadata conservatively, and clips inclusive losses
using the existing endpoint-aware coverage calculation. It is one partial
coverage input, not the full historical reader. See
`testing/A3_STREAM_QUEUE_LOSS_READ.md`. Full V3: 2,878 passed (seed 3145);
mypy 82 sources, Ruff lint/format, diff check and four selected mutants passed.
Next: compose global overflow epochs and state-baseline validity into typed
request coverage, then build retention and record retrieval. Durable loss-row
pruning and full HA integration remain separate work. No push or merge.

## Checkpoint — A2 historical baseline proof correction, 2026-10-21

While designing A3 global coverage at clean implementation parent `145a0b2`
and planning `e92234c`, found that A2's current-only baseline seed table
overwrote the first epoch's proof after a later seed/epoch. Added an atomic
per-epoch historical seed reference alongside the current index; it keeps
the earliest valid seed for the epoch's final invalidation generation and
survives subsequent epochs. Late earlier receipts can move the historical
start without rolling current state back. The A2 critical review has an
addendum; see `testing/A2_HISTORICAL_BASELINE_PROOF.md`. Full V3: 2,882
passed (seed 3145); mypy 82 sources, Ruff, diff check and four selected
mutants passed. A3 must validate the referenced fact, compose global epoch
coverage, and prune historical seed references under retention policy.
No live HA test, push or merge.

## Checkpoint — A3 global overflow coverage, 2026-10-21

At implementation parent `e836e8a` and clean planning `e92234c`, reread
Layer 0 §§4.0, 4.4, 4.6, §13 and the relevant registry dependencies. New
`storage/read_global_queue_coverage.py` projects open and closed global
epochs, durable closure receipts and per-key historical seeds into one
partial observation-coverage input. It validates a seed's committed state
fact, identity, append order, canonical instant and final invalidation
generation; absent or corrupt proof cannot certify state continuity. Two
epochs retain independent historical limits. See
`testing/A3_GLOBAL_QUEUE_COVERAGE.md`. Focused tests: 13 passed; four selected
mutants killed. Full V3: 2,895 passed at seed 3145; mypy 83 sources, Ruff
lint/format and diff check passed. Next: compose process/clock/source
coverage and retention with typed record retrieval; prune historical seed
references only when no supported read needs them. No push or merge.

## Checkpoint — riconciliazione planning 23d3e9d, 2026-10-21

Implementation `f090342` pulito; planning `23d3e9d` pulito e solo lettura.
Letti diff Layer 0–2 `e92234c..23d3e9d`, registry, workflow, backlog
CA4-133–150 e piano. La matrice `testing/SPEC_RECONCILIATION_20261021.md`
classifica gli impatti su codice/test e fasi. Due violazioni già presenti:
manca il claim riservato `system.health` e il candidato Sensor accetta due
producers sullo stesso readable signal path. Correggere ognuna in un blocco
separato con regressione fallente, cinque tecniche e gate completo; poi
riprendere A3 con la nuova spec. Nessun test runtime eseguito in questa sola
riconciliazione. Nessun push, merge o deploy.

## Checkpoint — claim riservato system.health, 2026-10-21

Planning `23d3e9d` Layer 0 §4 / Layer 1 §3.1 / CA4-143. Regressione
introdotta e fallita prima della correzione (assenza nel set core e collisione
con altro owner). `runtime/producer_staging.py` riserva ora l'esatto claim
evento a `layer6.system_health`. Suite focalizzata 82 passati; 29/29 mutanti
selezionati uccisi, compresi tre nuovi. Si veda
`testing/SYSTEM_HEALTH_CLAIM_RECONCILIATION.md`. Full V3 2,896 passati
(seed 3145), mypy 83 sorgenti, Ruff lint/format e diff check passati.
Prossimo blocco: correggere la duplicazione del readable signal path nello
staging Sensor con regressione prima del fix. Nessun push o merge.

## Checkpoint — Sensor readable signal path, 2026-10-21

Planning `23d3e9d` Layer 2 §3 / CA4-140. Una regressione ha prima
dimostrato che due Sensor con ID e fact diversi sul medesimo StateReadBinding
erano accettati. `runtime/sensor_staging.py` ora vieta il secondo binding
identico per State, Attribute e Calendar, anche se cambiano Location o fact;
percorsi distinti della stessa entità restano validi. Test focalizzati: 30
passati; 9/9 mutanti selezionati uccisi. Si veda
`testing/SENSOR_READ_PATH_RECONCILIATION.md`. Full V3 2,901 passati
(seed 3145), mypy 83 sorgenti, Ruff lint/format e diff check passati.
Prossimo: riprendere A3 da planning `23d3e9d`, coverage process/clock/source,
retention e recupero tipizzato. Nessun push o merge.

## Checkpoint — A3 clock-gap read, 2026-10-21

At implementation parent `31d818c` and clean planning `23d3e9d`, reread
Layer 0 §§3.5/4.4, the registry closure and existing clock SQL/coverage.
`storage/read_clock_gap_coverage.py` reads durable opening/closing rows by
gap id in one SQLite transaction. Open gaps continue through the requested
end; malformed/orphan/reversed metadata and pending acknowledgements cannot
certify completeness. This is one partial coverage input. See
`testing/A3_CLOCK_GAP_READ.md`: focused 7 passed, 4 selected mutants killed.
Full V3: 2,908 passed (seed 3145); mypy 84 sources, Ruff lint/format and
diff check passed. Next: compose process/clock/queue/global
and required-source coverage with retention and typed record retrieval; keep
historical seed pruning separate until supported windows are known. No push
or merge.

## Checkpoint — A3 retention assessment, 2026-10-21

At clean implementation parent `36178ea` and planning `23d3e9d`, reread
Layer 0 §§4.1/4.3/4.4 and Layer 1 value/instant dependencies. New pure
`storage/retention_coverage.py` assesses a required stream set from explicit
effective time floors, early-pruning markers and state predecessors. It
returns truncated on absent or untrusted proof; it never mistakes an
unavailable observation for pruning. See `testing/A3_RETENTION_ASSESSMENT.md`.
Focused 6 passed; five selected mutants killed. Full V3: 2,914 passed
(seed 3145); mypy 85 sources, Ruff lint/format and diff check passed. Next:
durable retention metadata/pruning and typed fact read; composing complete
historical results remains A3. No push or merge.

## Checkpoint — A3 canonical queued-fact decoder, 2026-10-21

At clean implementation parent `4c276a6` and planning `23d3e9d`, reread
Layer 0 §§4.0–4.4 and Layer 1 fact-value/provenance contracts. New
`storage/queued_fact_codec.py` reconstructs a validated HouseFact and its
append order from exact canonical queue bytes using an explicit staged
value decoder. It handles named frozen values without silently converting
their type, validates provenance and rejects byte-changing decode. See
`testing/A3_QUEUED_FACT_CODEC.md`. Focused 9 passed; 3 selected
non-equivalent mutants killed. Full V3: 2,923 passed (seed 3145); mypy 86
sources, Ruff lint/format and diff check passed. Next: durable record
selection plus pruning metadata and source availability; A3 is still open.
No push or merge.

## Checkpoint — A3 durable record selection, 2026-10-21

At implementation parent `54624d8` and clean planning `23d3e9d`, reread
Layer 0 §§4.0–4.4 and Layer 1 fact/time dependencies.
`storage/history_record_selection.py` stages an expression index over
existing and future committed facts and selects declared state/event streams
in a transaction. State selection keeps the latest at-or-before predecessor
and later ordered transitions; event selection follows both endpoint bits.
Orphan/mismatched rows fail closed. It does not claim historical coverage.
See `testing/A3_HISTORY_RECORD_SELECTION.md`. Focused 6 passed; four
selected mutants killed. Full V3 2,929 passed (seed 3145); mypy 87
sources, Ruff lint/format and diff check passed. Next: durable
retention/pruning metadata and source availability, then compose the typed
historical result. No push or merge.

## Checkpoint — A3 source availability assessment, 2026-10-21

At implementation parent `461a8cb` and clean planning `23d3e9d`, reread
Layer 0 §4.4 source-validity rules and Layer 1 fact/provenance dependencies.
`storage/source_availability.py` assesses `available=False` state intervals
from selected committed records plus explicit source-age gaps. Missing
predecessor or untrusted metadata reports unknown. This is a partial pure
calculation; durable source-gap boundaries remain to implement. See
`testing/A3_SOURCE_AVAILABILITY.md`. Focused 7 passed; four selected mutants
killed. Full V3 2,936 passed (seed 3145); mypy 88 sources, Ruff lint/format
and diff check passed. Next: durable source-gap
boundaries and reader, then typed historical-result composition. No push or
merge.

## Checkpoint — A3 durable source-age gaps, 2026-10-21

At implementation parent `30de96a` and planning `23d3e9d`, reread Layer 0
§4.4 and Layer 2 §3.2. `storage/sqlite_source_age_gaps.py` writes exact
idempotent source-age opening/closing boundaries only for durably bound
state streams and reads required streams into partial gap evidence. Open gaps
extend through request end; orphan/reversed/mismatched/pending proof is
unknown. See `testing/A3_SOURCE_AGE_GAP_SQL.md`. Focused 6 passed; three
selected mutants killed. Full V3 2,942 passed (seed 3145); mypy 89 sources,
Ruff lint/format and diff check passed. Next: durable
retention metadata/pruning, then one typed historical read composition.
No push or merge.

## Checkpoint — A3 early-pruning metadata, 2026-10-21

At implementation parent `ce59982` and planning `23d3e9d`, reread Layer 0
§4.3. `storage/sqlite_retention_markers.py` stores monotonic per-stream
latest-evicted-fact instants and reads them with durable binding/floor trust.
It is composable with an eventual atomic deletion but neither owns the
retention window nor performs pruning. See
`testing/A3_EARLY_PRUNING_MARKERS.md`. Focused 5 passed; three selected
mutants killed. Full V3 2,947 passed (seed 3145); mypy 90 sources, Ruff
lint/format and diff check passed. Next: effective
retention-floor metadata and pruning owner, then historical composition.
No push or merge.

## Checkpoint — A3 retention time floors, 2026-10-21

At implementation parent `8ad1969` and planning `23d3e9d`, reread Layer 0
§§3.2/4.3 and Layer 1 instant rules. `storage/retention_time_floors.py`
computes the exact 14-day-or-longer staged per-type floor;
`storage/sqlite_retention_time_floors.py` preserves the last applied
time-pruning cutoff durably and combines it with that target at read time.
No deletion or count/global pressure handling yet. See
`testing/A3_RETENTION_TIME_FLOORS.md`. Focused 6 passed; three selected
mutants killed. Full V3 2,953 passed (seed 3145); mypy 92 sources, Ruff
lint/format and diff check passed. Next: atomic
background pruning with latest-state protection and exact coverage markers,
then typed historical-result composition. No push or merge.

## Checkpoint — A3 ordinary time pruning, 2026-10-21

At implementation parent `3ada10e` and planning `23d3e9d`, reread Layer 0
§4.3 acceptance for stable/latest state, superseded state and events.
`storage/time_pruning.py` validates committed facts and bindings, removes
expired superseded state and event records in background, protects latest
state by FactIdentityKey, and advances the durable type cutoff atomically
only when deletion occurs. Count/global pressure remains separate. See
`testing/A3_TIME_PRUNING.md`. Focused 6 passed; four selected mutants
killed. Full V3 2,959 passed (seed 3145); mypy 93 sources, Ruff lint and
diff check passed. Format check and focused six passed after one test
formatting fix. Next: per-type count ceiling,
global watermark and early-pruning marker composition, then historical
result composition. No push or merge.

## Checkpoint — A3 per-type count ceiling, 2026-10-21

At implementation parent `0f4d472` and planning `23d3e9d`, reread Layer 0
§4.3 and count/stream-isolation acceptance. The validated retained-fact
inventory is shared by time pruning and new `storage/count_pruning.py`.
Count maintenance defaults to 50,000 records per type, deletes oldest
evictable records, protects each latest state, and writes per-stream latest
evicted instants atomically. Protected cardinality over limit is reported.
See `testing/A3_COUNT_PRUNING.md`. Count/time focused 11 passed; four new
mutants and four existing time-prune mutants killed. Full V3 2,964 passed
(seed 3145); mypy 95 sources, Ruff lint/format and diff check passed.
Next: 512 MiB global watermark, then historical result
composition. No push or merge.

## Checkpoint — A3 global retention watermark, 2026-10-21

At implementation parent `cfdb60a` and planning `23d3e9d`, reread Layer 0
§4.3 watermark and latest-state acceptance. New
`storage/global_retention_watermark.py` measures the fact table plus indexes
with SQLite dbstat, evicts globally oldest eligible records until at/below
512 MiB (or a stricter staged limit), writes stream markers atomically and
reports pressure when only latest states remain. See
`testing/A3_GLOBAL_RETENTION_WATERMARK.md`. Focused 5 passed; three
selected mutants killed. Full V3 2,969 passed (seed 3145); mypy 96 sources,
Ruff lint/format and diff check passed. Next: compose
the typed historical read and then integrate maintenance and metadata
pruning into the A3 owner. No push or merge.

## Checkpoint — A3 typed historical result composition, 2026-10-21

At implementation parent `4971895` and planning `23d3e9d`, reread Layer 0
§§4.1/4.3/4.4. `storage/historical_result.py` combines exact selected
streams, retention floors/early markers and independent process, clock,
ordinary/global queue and source coverage into the specified typed result.
Missing proof cannot certify completeness. See `testing/A3_HISTORICAL_RESULT.md`.
Focused 7 passed; four selected mutants killed. Full V3 2,976 passed
(seed 3145); mypy 97 sources, Ruff lint/format and diff check passed.
Next: one SQLite transaction owner for all A3 readers and result
composition; then supported-window metadata pruning and A3 critical review.
No push or merge.

## Checkpoint — A3 one-transaction historical read, 2026-10-21

At implementation parent `f38a30e` and planning `23d3e9d`, reread Layer 0
§§4.1/4.3/4.4/4.6 and the Layer 1/2 dependencies. New
`storage/read_historical_result.py` validates the exact staged request,
streams and retention types; it reads committed facts and every partial
retention/continuity proof in one explicit SQLite transaction and returns
the typed result. Pending-boundary acknowledgements stay explicit. See
`testing/A3_HISTORICAL_READ_OWNER.md`. Focused 5 passed; three selected
mutants killed. Full V3 2,981 passed (seed 3145); mypy 98 sources, Ruff
lint/format and diff check passed. Next: supported-window metadata pruning,
maintenance/read integration and critical A3 review. A3 remains open.
No push or merge.

## Checkpoint — A3 obsolete early-pruning markers, 2026-10-21

At implementation parent `56e408a` and planning `23d3e9d`, reread Layer 0
§4.3. New `storage/prune_retention_metadata.py` discards a stream's
early-pruning marker only when a durable *applied* ordinary cutoff is
strictly later and, for state, a later protected latest record exists.
It validates retained facts and runs in the background writer transaction.
See `testing/A3_PRUNE_RETENTION_METADATA.md`. Focused 4 passed; three
selected mutants killed. Full V3 2,985 passed (seed 3145); mypy 99
sources, Ruff lint/format and diff check passed. Next: source-age and
historical baseline metadata pruning, maintenance integration and critical
A3 review. A3 remains open. No push or merge.

## Checkpoint — A3 source-age metadata pruning, 2026-10-21

At implementation parent `dcb91d6` and planning `23d3e9d`, reread Layer 0
§4.4 and Layer 2 §3.2. New `storage/prune_source_age_gaps.py` removes only
closed source-age gaps outside the staged supported history windows. The
source-gap schema now retains a per-stream durable pruning floor; older
reads become untrusted, including after restart or a longer new retention
declaration. Open, newer and unrelated gaps remain. See
`testing/A3_PRUNE_SOURCE_AGE_GAPS.md`. Focused 10 passed; three selected
mutants killed. Full V3 2,989 passed (seed 3145); mypy 100 sources, Ruff
lint/format and diff check passed. Next: historical baseline reference
pruning, maintenance integration and critical A3 review. A3 remains open.
No push or merge.

## Checkpoint — A3 pruned historical seed proof, 2026-10-21

At implementation parent `354d2ac` and planning `23d3e9d`, reread Layer 0
§§4.3/4.4/4.6. A failing regression showed that legitimate ordinary time
pruning of a superseded baseline seed made later global-overflow coverage
unknown. `read_global_queue_coverage.py` now uses the durable seed ledger
and cycle marker when an applied type cutoff or stream early-pruning marker
explains the fact's absence. Unexplained deletion and present corruption
stay unknown. See `testing/A3_PRUNED_SEED_PROOF.md`. Focused 16 passed;
seven selected mutants killed. Full V3 2,992 passed (seed 3145); mypy
100 sources, Ruff lint/format and diff check passed. Next: prune historical
baseline references only after supported reads no longer need them; then
integrate maintenance and perform critical A3 review. A3 remains open.
No push or merge.

## Checkpoint — A3 later-epoch historical seed, 2026-10-21

At implementation parent `d50c5e2` and planning `23d3e9d`, reread Layer 0
§4.6. A failing regression showed that an earlier unseeded state key
stayed incomplete even after a later overflow epoch durably seeded it.
`read_global_queue_coverage.py` now finds the first valid seed in the
current or subsequent epochs and ends the earlier uncovered interval at
that seed instant. See `testing/A3_LATER_EPOCH_SEED.md`. Focused 18 passed;
eight selected mutants killed. Full V3 2,994 passed (seed 3145); mypy
100 sources, Ruff lint/format and diff check passed. Next: bounded
historical seed-reference pruning, maintenance integration and critical
A3 review. A3 remains open. No push or merge.

## Checkpoint — A3 historical seed-reference pruning, 2026-10-21

At implementation parent `c755637` and planning `23d3e9d`, reread Layer 0
§§4.3/4.4/4.6. New `storage/prune_historical_seeds.py` deletes an older
per-key/per-epoch seed reference only after a later valid seed for the same
key is at or before the staged supported-read floor. It preserves the
newest reference and validates durable proof before deletion. See
`testing/A3_PRUNE_HISTORICAL_SEEDS.md`. Focused 20 passed; three selected
mutants killed. Full V3 2,996 passed (seed 3145); mypy 101 sources, Ruff
lint/format and diff check passed. Next: integrate A3 maintenance in one
ordered owner, then run a critical A3 contract review. A3 remains open.
No push or merge.

## Checkpoint — A3 startup schema integration, 2026-10-21

At implementation parent `3f83770` and planning `23d3e9d`, reread Layer 0
§§4.1/4.3/4.4/4.6. A failing startup regression showed that the HA writer
did not stage A3 history/retention/source-age schema. The startup schema
transaction now creates those tables and the history lookup index, and its
required-object inventory detects missing tables/index on restart. See
`testing/A3_STARTUP_SCHEMA.md`. Focused 23 passed; eight selected mutants
killed. Full V3 3,003 passed (seed 3145); mypy 101 sources, Ruff lint/format
and diff check passed. Next: one ordered background A3 maintenance owner,
then critical A3 review. A3 remains open. No push or merge.

## Checkpoint — A3 ordered history maintenance, 2026-10-21

At implementation parent `876e125` and planning `23d3e9d`, reread Layer 0
§§4.3/4.4. New `storage/history_maintenance.py` composes time, count and
global retention plus seed, early-marker and source-age metadata pruning in
one writer transaction. It requires exact durable stream inventory; pending
source boundaries skip only their metadata pruning, and a late error rolls
back earlier deletions. See `testing/A3_HISTORY_MAINTENANCE.md`. Focused 5
passed; three selected mutants killed. Full V3 3,008 passed (seed 3145);
mypy 102 sources, Ruff lint/format and diff check passed. Next: critical
A3 review against current planning and the A2/A4 integration boundary.
A3 remains open. No push or merge.

## Checkpoint — A3 accounted-watermark read gate, 2026-10-21

At implementation parent `f186325` and planning `23d3e9d`, reread Layer 0
§4.4. A failing regression showed a historical read could claim complete
observation without a durable accounted continuity watermark. New
`storage/read_continuity_watermark.py` and mandatory input to both historical
composers require a matched acknowledged watermark through the request end.
Missing, lagging, malformed or pending proof returns
`continuity_metadata_unknown`. See `testing/A3_WATERMARK_READ_GATE.md`.
Focused 18 passed; 11 selected mutants across reader/owners killed. Full
V3 3,014 passed (seed 3145); mypy 103 sources, Ruff lint/format and diff
check passed. Next: finish critical A3 contract review and record remaining
A4 wiring boundaries. A3 remains open. No push or merge.

## Checkpoint — A3 critical review and mechanism closure, 2026-10-21

At clean implementation `b8d2efe` and clean authoritative planning
`23d3e9d`, reviewed Layer 0 §§4.0–4.4/4.6 with Layer 1/2 dependencies,
the A3 reader/retention/watermark modules, startup staging and tests.
The review found no remaining concrete storage/history mechanism mismatch
after the separately verified startup, pruned-seed, later-seed and
accounted-watermark corrections. See
`testing/A3_CRITICAL_REVIEW_20261021.md`. A3 closes as the mechanism
dependency for A4; HA scheduling, producer inventory/acknowledgements,
source-age emission, diagnostics and live integration remain A4 work.
The last code gate was 3,014 V3 tests passing (seed 3145), mypy 103
sources, Ruff lint/format and diff check. This documentation-only review
did not rerun tests. Next: read A4's owning spec and dependency closure
before implementing its first verified block. No push or merge.

## Checkpoint — A4 HA historical read boundary, 2026-10-22

At implementation parent `bb5a20b` and clean authoritative planning
`23d3e9d`, read Layer 0 §§4.1/4.4, Layer 2 §3.2 and the Layer 3 slow-path
consumer. `HAStartupRuntime.read_history` dispatches the staged A3 read on
the dedicated SQLite worker, substitutes the matched startup process-gap
reader, settles success/failure/cancellation, and permits an explicit retry
after failure. Other partial readers still require the complete live producer
inventory and matched acknowledgements; this boundary does not assert them.
See `testing/A4_HA_HISTORY_READ.md`. Focused 12 passed; three selected
mutants killed. Full V3 suite 3,019 passed (seed 3145); mypy 103 source
files, Ruff lint/format and diff check passed. Next: compose the A4
coordinator-owned producer inventory and matched end-of-cycle path before
enabling periodic watermark advancement. No push or merge.

## Checkpoint — A4 HA history maintenance boundary, 2026-10-22

At implementation parent `8a5fe9a` and planning `23d3e9d`, reread Layer 0
§§4.3/4.4 and the A3 maintenance owner. `HAStartupRuntime.maintain_history`
dispatches the staged operation on the dedicated SQLite worker, exposes its
typed retention/pressure result, distinguishes deletion from a no-op, and
settles failure/cancellation with explicit retry. The A3 operation itself
rejects a mismatched durable binding inventory. See
`testing/A4_HA_HISTORY_MAINTENANCE.md`. Focused 4 passed; three mutants
killed. Full V3 3,023 passed (seed 3145); mypy 103 sources, Ruff lint/format
and diff check passed. Next: establish a complete coordinator-owned producer
inventory and end-of-cycle acknowledgement path, then schedule the 60-second
watermark and maintenance recurrence. No push or merge.

## Checkpoint — A4 previous-cycle snapshot, 2026-10-22

At implementation parent `408e2fe` and planning `23d3e9d`, reread Layer 0
§4.1 and Layer 1 state identity. New `runtime/previous_cycle.py` holds an
immutable declared-key view, accepts exactly one final result per key after a
successful cycle, leaves genuine absence as `None`, preserves frozen older
views, and invalidates impacted keys at a generation boundary. It does not
pre-hydrate from durability without the future single-use clean marker.
See `testing/A4_PREVIOUS_CYCLE.md`. Focused 13 passed; three selected mutants
killed. Full V3 3,036 passed (seed 3145); mypy 104 sources, Ruff lint/format
and diff check passed. Next: compose the Layer 0/1 runner around one clock
instant, pinned generation and explicit successful-cycle seal, then add
clean-marker startup/stop and clock continuity. No push or merge.

## Checkpoint — A4 Layer-0/1 cycle lease, 2026-10-22

At implementation parent `3900229` and planning `23d3e9d`, reread Layer 0
§§3.5/4.1/4.4 and the A4 development plan. New
`runtime/cycle_runner.py` composes one clock tick, pinned state-generation
context and frozen prior view, requires an explicit input barrier, validates
final keys before state completion and seals prior state only on success.
It refuses a state-generation or previous-declaration swap during the cycle;
abort releases the allocator. `PreviousCycleOwner.validate_seal` supports
the ordering without mutating the prior view. See
`testing/A4_CYCLE_RUNNER.md`. Focused 19 passed; three mutants killed. Full
V3 3,042 passed (seed 3145); mypy 105 sources, Ruff lint/format and diff
check passed. Next: clean-shutdown marker and single-use startup hydration,
then orderly drain/stop and clock-boundary ownership. Real producer and HA
intake proof follows B1/C3/D1. No push or merge.

## Checkpoint — A4 clock-gap boundary owner, 2026-10-22

At implementation parent `0c3108a` and planning `23d3e9d`, reread Layer 0
§§3.5/4.4. New `storage/clock_gap_owner.py` records independent correction
intents, assigns stable run-scoped ids, tracks periodic ends at a later cycle,
registers each boundary as a continuity obligation, and publishes opening/
closing receipts only after matched SQLite settlement. Failed writes remain
pending for explicit retry. See `testing/A4_CLOCK_GAP_OWNER.md`. Focused 4
passed; three mutants killed. Full V3 3,046 passed (seed 3145); mypy 106
sources, Ruff lint/format and diff check passed. Next: connect this owner to
the clock observer and system recurrence, then implement clean marker,
orderly drain/stop and crash/restart validation. No push or merge.

## Checkpoint — A4 system clock recurrence, 2026-10-22

At implementation parent `5ba35cc` and planning `23d3e9d`, reread Layer 0
§§3.5/4.4. New `adapters/ha/clock_recurrence.py` installs one 60-second
standing interval, calls the periodic clock comparator and drains the
`ClockGapOwner` through the worker outside the HA event loop. Failed
boundaries remain pending for an explicit next-tick retry, and overlapping
ticks do not start a second worker task. The Layer-0/1 runner now calls the
same gap owner's cycle-tick completion port before opening its state context.
See `testing/A4_CLOCK_RECURRENCE.md`. Focused 11 passed; five selected
mutants killed. Full V3 3,051 passed (seed 3145); mypy 107 sources, Ruff
lint/format and diff check passed. Next: extend this one recurrence with a
watermark attempt only from complete accounting/producer proof; then clean
marker, orderly stop and recovery. No push or merge.

## Checkpoint — A4 accounted clock recurrence, 2026-10-22

Planning `23d3e9d` Layer 0 §§4.1/4.4 and A4 plan. The existing 60-second
HA recurrence now drains matched clock boundaries and then invokes the A3
continuity watermark owner with explicit producer accounting state. The
default unavailable-producer state is incomplete, so no empty tick can
certify history until B1/C3/D1 supplies a validated active inventory. The
same accounting inventory and SQLite host carry both kinds of work.
Failed watermark writes retry their original observation instant. See
`testing/A4_CLOCK_WATERMARK_RECURRENCE.md`. Full V3 suite: 3,056 passed;
eight targeted recurrence mutants killed; mypy/Ruff/diff checks passed.
Next: clean-shutdown marker single-use startup prehydration, orderly drain
and stop, then crash/restart validation. No push or merge.

## Checkpoint — A4 clean-marker atomic startup consumption, 2026-10-22

Planning `23d3e9d` Layer 0 §4.1 and CA4-138. A versioned clean-cycle
marker now requires an exact orderly observation stop and the latest
committed cycle for its run. Startup removes it in the same SQLite
transaction that opens the process interruption and returns only a
candidate token. A mismatched token is spent without hydration; rollback
preserves it. See `testing/A4_CLEAN_MARKER_CONSUMPTION.md`. Focused 60
passed, full V3 3,066 passed, four mutants killed, mypy 108 sources,
Ruff and diff checks passed. Next: stage active generation and declared
keys, read exact prior values after successful single-use consumption,
then orderly drain/stop and crash/restart validation. No push or merge.

## Checkpoint — A4 clean-marker process-kill boundaries, 2026-10-22

Three real child processes were killed with `SIGKILL` before marker COMMIT,
after marker COMMIT, and after startup-opening COMMIT. Reopening the disk
database proved rollback, exactly-once marker consumption and retention of
the open process gap after the second crash. See
`testing/A4_CLEAN_MARKER_CONSUMPTION.md`. Full V3 suite: 3,069 passed;
mypy 108 sources, Ruff and diff checks passed. Next: generation-matched
previous-cycle pre-hydration and orderly stop composition. No push/merge.

## Checkpoint — A4 previous-cycle clean pre-hydration, 2026-10-22

Planning `23d3e9d` Layer 0 §4.1, Layer 2 §5.8 and CA4-138. The clean
marker write now persists exact snapshot rows for all declared prior-cycle
keys, including absent values, after matching each present value to the
latest committed durable state. Startup atomically consumes marker and
rows. The HA boundary decodes and installs them only with a matching
validated active generation ID and exact declarations; the current
startup reader itself grants no generation authority. See
`testing/A4_PREVIOUS_CYCLE_PREHYDRATION.md`. Focused 50 passed, full V3
3,073 passed, six mutants killed, mypy 108 sources and Ruff/diff checks
passed. Next: orderly drain/stop coordination and crash/restart matrix.
No push/merge.

## Checkpoint — A4 HA orderly stop, 2026-10-22

Planning `23d3e9d` Layer 0 §§4.1/4.4. `HAStartupRuntime` now has a
complete-intake closure method and binds `HAOrderlyStop` to its gate and
worker. The shutdown owner quiesces intake, waits for the standing clock
recurrence, freezes accounting, drains accepted work, records a matched
observation stop and only then writes the clean-cycle marker. An unavailable
producer inventory, blocked producer or pending audit leaves the stop
unrecorded. Failed and cancelled writes retain exact retry state. See
`testing/A4_HA_ORDERLY_STOP.md`. Focused 9 passed, full V3 3,082 passed,
five mutants killed; mypy 109 sources, Ruff and diff checks passed.
Next: complete A4 restart/clock/stop matrix and critical spec audit before
declaring the Layer-0/1 mechanism milestone. B1/C3/D1 own real producer
ports. No push or merge.

## Checkpoint — A4 durable clock floor and restart matrix, 2026-10-22

Planning `23d3e9d` Layer 0 §§3.5/4.1/4.4. Startup now reads the greatest
durably committed cycle or observation boundary on the SQLite worker and
exposes one floor-seeded `CycleClock` for both cycle and periodic comparisons.
Tests cover every persisted boundary, clock regression/equality/forward
start, corrupt metadata and five real SIGKILL commit boundaries (marker,
opening, stop). See `testing/A4_DURABLE_CLOCK_FLOOR.md`. Focused 45 passed;
full V3 3,101 passed; four mutants killed, mypy 110 sources, Ruff and diff
checks passed. A4 is **not yet complete**: Layer 0 §7 Recovery/checkpoint
and parts of §9 runtime health remain unimplemented, with §7.4 command and
confirmation behavior dependent on C1/D2. Next: define the A4-owned minimal
Recovery/checkpoint mechanism from the authoritative §7 contract and its
Layer-2/5 dependencies, then verify it in a separate block. No push/merge.

## Checkpoint — A4 critical-entity checkpoint partition, 2026-10-22

Planning `23d3e9d` Layer 0 §§4.1/7.3/8 and Layer 1 §3. The startup schema
now includes the critical-entity checkpoint partition. A prepared allowlist
copies and bounds each normalized projection; invalid or missing entries
omit only that entity and erase its stale baseline in the next atomic
replacement. Strict reads deny malformed or noncanonical snapshots, and
replay cannot replace a newer checkpoint instant. See
`testing/A4_CRITICAL_ENTITY_CHECKPOINT.md`. Focused 41 passed, full V3
3,115 passed, three mutants killed, mypy 111 sources, Ruff/diff passed.
Next: own the dirty checkpoint and 60-second cadence, then freeze the
read-only Recovery view. Classification thresholds and settling transitions
remain an open user-spec decision; Layer-2/5/6 target and confirmation
behavior follows C1/D2. No push/merge.

## Checkpoint — A4 CA4-151 observation-set alignment, 2026-10-22

Planning `718d16b` supersedes the earlier open classification decision.
Layer 0 §7.1 now defines the recovery rule and Layer 2 §2.5 pushes a frozen
`RecoveryObservationSet`; its Sensor field is staged. The formerly separate
critical allowlist is replaced by exact set membership and a generation/
fingerprint-gated `v2` SQLite checkpoint. The observation-entry dirty owner
coalesces changes and retries the original failed snapshot. See
`testing/A4_CA4151_OBSERVATION_CHECKPOINT.md`. Full V3 3,129 passed, six
selected mutants killed, mypy 113 sources, Ruff and diff checks passed.
Next: implement the pure Layer-0 recovery classification and entity labels
from §7.1–§7.2, then compose the 60-second recurrence, immediate triggers,
target/confirmation partition and HA read-only view in verified blocks.
Layer-2 full set production remains C1. A4 is not complete. No push/merge.

## Checkpoint — A4 recovery availability rule, 2026-10-22

Planning `718d16b` Layer 0 §7.1/§13. The pure O(1) rule for startup,
degraded and settling states now consumes declared set size, first-read and
unavailable counts, and the last availability transition. It enforces the
60-second startup and 120-second stable settling boundaries. See
`testing/A4_RECOVERY_AVAILABILITY.md`. Power-episode detection, intake
counter ownership, generation cutover and `FrozenRecoveryView` remain open.
Full V3 3,140 passed, three selected mutants killed, mypy 114 sources,
Ruff and diff checks passed. Next: implement the CA4-151 power-pattern and
power-evidence rules without reading the live Layer-2 registry. No push/merge.

## Checkpoint — A4 CA4-151 power evidence, 2026-10-22

Planning `718d16b` Layer 0 §7.1/§13. A pure post-start assessment now
distinguishes a declared power Sensor's off-to-on evidence from the fallback
pattern of at least half the checkpoint-baselined members; an empty baseline
cannot establish a pattern. See `testing/A4_RECOVERY_POWER_EVIDENCE.md`.
The upstream first-read comparison, episode identity, availability counter
owner, §7.2 labels and frozen cycle view remain open. Next: compose those
owners and verify the full Recovery state machine. Full V3 3,150 passed,
three selected mutants killed, mypy 115 sources, Ruff and diff checks passed.
No push/merge.

## Checkpoint — A4 recovery observation intake, 2026-10-22

Planning `718d16b` Layer 0 §7.1/§13. A process-start owner now maintains
unread, unavailable and last-transition state for the pushed set at fresh
intake, and gives the pure availability rule O(1) cycle inputs. See
`testing/A4_RECOVERY_OBSERVATION_INTAKE.md`. Generation cutover, checkpoint
value comparison, episode state and FrozenRecoveryView remain open. Full V3
3,156 passed, three selected mutants killed, mypy 116 sources, Ruff and diff
checks passed. Next: compose the first-read/baseline and episode owner.
No push/merge.

## Checkpoint — A4 first-read baseline comparison, 2026-10-22

Planning `718d16b` Layer 0 §§7.1/7.3/13. The first-read owner now matches
the active observation-set identity to the durable checkpoint and records
only baselined members and first-read unavailable/different flags. See
`testing/A4_RECOVERY_FIRST_READS.md`. The current-value producer, power
episode, generation cutover, §7.2 labels and frozen view remain open. Next:
compose episode state from the verified pure inputs. Full V3 3,161 passed,
three selected mutants killed, mypy 117 sources, Ruff and diff checks passed.
No push/merge.

## Checkpoint — A4 silent baselined member correction, 2026-10-22

Layer 0 §7.1 counts a member without a fresh post-start read as unavailable.
Critical review found the first-read pattern omitted such a member at the
60-second timeout. It now contributes to the unavailable numerator while
unread and is replaced by its actual comparison when its first read arrives.
See the addendum in `testing/A4_RECOVERY_FIRST_READS.md`. Next: settle this
correction, then review the set-key constraints and episode owner. Full V3
3,162 passed, four selected mutants killed, mypy 117 sources, Ruff and diff
checks passed. No push/merge.

## Checkpoint — A4 CA4-151 compliance audit, 2026-10-22

Implementation `1e39b33` and planning `718d16b` were clean at review
start. `testing/A4_CA4151_COMPLIANCE_REVIEW.md` maps the implemented A4
slices to Layer 0/2 and records the still-open composition, checkpoint,
health and C1 boundaries. A4 is not complete. Developer feedback is pending
on the simultaneous power/degraded state precedence in §7.1; do not encode
that choice before the answer. Next: use the answer for the episode-state
owner, while independent immediate-checkpoint and §9 health work may proceed.
The audit changed documentation only and did not rerun tests. No push/merge.

## Checkpoint — A4 recovery member-key parser correction, 2026-10-22

Planning `718d16b` Layer 0 §7.1 / Layer 2 §6 does not restrict `/` inside
Actuator IDs or channel IDs. The prior exact-one-separator parser rejected a
potentially valid pushed key. It now requires a separator without claiming
that the component alphabet is slash-free. See
`testing/A4_RECOVERY_MEMBER_KEYS.md`. Next: compose the episode owner and
audit the unresolved A4/C1 interfaces. Full
V3 3,161 passed, two selected mutants killed, mypy 117 sources, Ruff and
diff checks passed. No push/merge.

## Checkpoint — A4 Recovery entity labels, 2026-10-22

Planning `718d16b` Layer 0 §7.2. A pure rule now distinguishes an already
established checkpoint difference with known power-on/reset behavior from
one with unknown cause; neither label proves an offline action. See
`testing/A4_RECOVERY_ENTITY_LABELS.md`. Real Layer-2 known-behavior input,
full episode composition and FrozenRecoveryView remain open. Next: complete
the simultaneous power/degraded precedence after the requested developer
feedback. Full V3 3,167 passed, two selected mutants killed, mypy 118
sources, Ruff and diff checks passed. No push/merge.

## Checkpoint — A4 checkpoint clock floor and set cutover, 2026-10-22

Planning `718d16b` Layer 0 §§3.5/7.1/7.3. The dirty checkpoint owner now
floors a write after wall-clock regression to the successor of its last
matched durable instant. A changed pushed set starts dirty even with no new
projection and clears stale durable entries. See
`testing/A4_CHECKPOINT_CLOCK_FLOOR.md`. Next: attach the 60-second
recurrence and immediate-write triggers. Full V3 3,171
passed, five selected mutants killed, mypy 118 sources, Ruff and diff checks
passed. No push/merge.

## Checkpoint — A4 checkpoint 60-second recurrence, 2026-10-22

Planning `718d16b` Layer 0 §§3.1/7.3. A system-owned elapsed
`IntervalRecurrence(Window(60))` drives the observation-entry checkpoint
through the serialized writer, with clean-tick no-I/O, exact retry and
coalesced overlapping ticks. See `testing/A4_CHECKPOINT_RECURRENCE.md`.
It is not yet installed into HA startup because target and confirmation
partitions and immediate triggers still need composition. Next: implement
the immediate trigger boundary and review the episode-state decision. Full V3
3,175 passed, three selected mutants killed, mypy 119 sources, Ruff and diff
checks passed. No push/merge.

## Contract reconciliation — CA4-151/152, 2026-10-22

The authoritative planning worktree was clean at `0ca57a3` and was read
only. Read its registry/workflow, Layer 0 §§7.1–7.3 and §13, Layer 2
§§2.5/3, and the CA4-151/152 review records. This table maps the approved
rules to existing slices and the remaining A4/C1 work.

| Issue and contract | Existing implementation | Required A4/C1 boundary and acceptance |
|---|---|---|
| CA4-151 (`718d16b`): Layer 2 pushes one frozen `RecoveryObservationSet` at every composed-generation cutover. Members are every Actuator channel with `power_recovery_policy != "never"`, every Sensor marked `observed`, and at most one Sensor marked `power_evidence`; the latter must be a boolean state Sensor at casa. The set replaces the checkpoint allowlist. | `RecoveryObservationSet` validates canonical membership, order, generation and fingerprint. Sensor role and uniqueness staging exist; the `v2` checkpoint uses exact set membership. No complete Actuator/Sensor generation producer or commit handoff exists. | **C1** builds the complete set from the candidate generation, rejects a second/invalid power Sensor, and pushes it atomically with composition commit. **A4** switches intake, baseline matching and checkpoint membership at that cutover; no live Layer-2 registry lookup or separate allowlist. Test removal, policy change, changed fingerprint and empty set. |
| CA4-151: Layer-0 core classification uses member `available` and time: startup ends at all first fresh reads or 60 s; power evidence is off→on during downtime or, without it, at least 50% of baselined members unavailable/changed at first read; degraded starts at `max(2, ceil(|S|/2))` unavailable; settling ends after 120 s without degradation or availability transition. Intake updates counters so each cycle is O(1). | Pure availability and power rules, fresh-intake counters and first-read baseline comparison exist as separate slices. Episode ownership, power-sensor transition source, generation cutover and frozen cycle view are not composed. | **A4** composes one pre-DAG owner, including the 60 s timeout for silent members, empty/singleton sets, exact 50% thresholds, transition reset at 119 s and absent baselines. Freeze `FrozenRecoveryView` at the cycle barrier; preserve O(1) cycle work. **C1** supplies the declared power-sensor role; A4 derives transition evidence from its intake. |
| CA4-152 (`0ca57a3`): same-cycle precedence is `startup_recovery` > `degraded_recovery` > `power_recovery` > `recovery_settling` > `normal`. Power evidence still mints one `recovery_episode_id` while startup/degraded is shown. After degradation clears, the episode goes to settling, never back to power; §7.4 reconciles once, after `normal`. | The availability rule has no episode ID or combined precedence. The CA4-151 compliance audit's request for a developer decision is superseded by this planning commit. | **A4** owns a stable episode ID and state transitions independent of the displayed state; freeze the ID with each cycle view. Test startup+power, degraded+power, degradation during an open episode, clearing to settling, 120 s to normal and one §7.4 reconciliation. **C1** has no state-precedence rule. |
| CA4-153 (`668c43d`): Layer 1 `FactValueContract` types each state claim; Layer 2 derives contracts across the Fusion DAG and passes ordered `input_contracts` to a Formula validator returning `ResolvedFormulaPlan(configuration, output_contract)`. Core numeric hysteresis/difference validate units at staging, self-memory receives the declared output contract. Layer 0 impact, Layer 4 slots/templates and Layer 7 extensions use the same type. | Sensor and Fusion claim contracts now derive in DAG order. Formula validators receive ordered contracts; numeric formulas reject unit mismatch and runtime values violating their declared kind. The composed Layer-0 impact record still has no value-contract comparison. | **C1** completes composed impact and consumer binding checks, including unit/vocabulary/schema changes. **A4** has no new recovery-state rule. Layer 0/4/7 consumers compare the same typed contract in their own staging slices. Acceptance: Layer 2 §9 CA4-153. CA4-154 resolved Mapping output typing. |
| CA4-154 (`1aba40d`): `MappingInterpretation` output set (mapped values plus explicit default) must be nonempty and exactly boolean or distinct nonempty strings. `None`, numbers, objects and mixed boolean/string outputs reject at staging; `NO_DEFAULT` alone means unavailable for an unmapped raw input. The Sensor contract is boolean or canonical categorical vocabulary. | Mapping staging and archived Mapping Sensor decoding reject invalid outputs; `SensorCandidate.value_contracts` derives closed Sensor contracts and Fusion staging propagates them. | **C1** still needs composed impact comparison; archive reload rejects old invalid mappings. No V2 compatibility path. Acceptance: Layer 2 §9 CA4-154. |
| CA4-155 (`aa8ed5b`): `FactValueContract` gains `structured(schema_id)`; `household.guest_stay.v1` and `household.planned_absence.v1` have exact closed schemas. No Fusion or Formula accepts structured inputs; consumer equality is exact schema ID and a schema-version change is breaking. | The fourth contract kind, two core schema registrations, closed value dataclasses and complete-candidate Fusion/Formula input rejection are implemented. `FusionCandidate.value_contracts` publishes both core contracts. Composed impact and Layer-3/5/7/8 consumer bindings remain separate slices. | **C1** compares exact schema IDs in impact and consumer binding, marking a version change breaking. **A4** has no new recovery rule. Acceptance: Layer 2 §9 CA4-155. |
| CA4-156 (`aa8ed5b`): Formula staging compiles, declares output from partial contracts with `None` at self-memory, then validates with self slots filled; the validator cannot change the declared output. Self edges stay outside the DAG. | The registry, topological pass, active plan and typed archive restage use the three-step order. Numeric difference/hysteresis resolve units and self-memory; staging rejects validator output changes and structured Formula values. | **C1** uses the resolved plans in composed impact/activation; archive restage recomputes order and contracts and checks stored semantics. Acceptance: Layer 2 §9 CA4-156. |
| CA4-157 (`aa8ed5b`): an empty `KeywordClassifier` is invalid at staging; Calendar contracts have a nonempty canonical category vocabulary. Old empty archives fail restage via Layer 0 §4.7 impact/diagnostics. | Classifier staging now rejects empty categories; Calendar archive restage invokes that staging path. Regression tests first showed the previous acceptance and late generic failure. | **C1** keeps this check at classifier construction and verifies upgrade restage rejects the archived Sensor. The activation owner still needs to classify affected consumers/diagnostics. Acceptance: Layer 2 §9 CA4-157. |
| CA4-158 (`ed46e7a`): core producers outside ordinary Sensor/Fusion use a stable id, semantic implementation version and SHA-256/RFC-8785 fingerprint over `[core_producer_id, implementation_version, schema_id, inputs]`. Untracked household presence uses an empty tracked-id list; guest stay uses normalized keyword/calendar/default-room inputs; planned absence uses normalized keyword/calendar inputs. Panel declarations and calendar windows are excluded. | The three exact signatures are staged, indexed by claim, compared in the Layer-2 producer delta and persisted in `resolved_execution.core_producers`. Guest keyword/default-room changes classify as `semantic_only`; a first tracked resident replaces the fixed producer with generated Fusion. Strict archive restage rejects a changed signature or the old four-map envelope. | **C1** still needs the composed bootstrap code-upgrade invalidation/classification owner and remaining consumer stagers. Verify calendar-source changes and schema-version `breaking` at the composed consumer boundary. Acceptance: Layer 2 §9 CA4-158. |
| CA4-159 (`b74eb49`): Layer 0 composes finite exact `EventProducerDeclaration(fact_type, where, owner_id)` records from staged producers into an `(fact_type, Location)` inventory. Layer-3 event consumers require that exact key; removal is `breaking`, and an undeclared runtime append is a producer contract violation with an O(1) lookup and Layer-0 diagnostic. | Exact event composition and immutable O(1) index exist. The candidate derives Actuator events and `system.health` at casa. Layer-4 prerequisites derive the four reviewed casa transition episode declarations and compose validated casa adapter state/event claims into one candidate inventory, but no semantic generation installs them yet. Layer-3 event slots, anchors and outcomes reject undeclared keys; removal/owner change is breaking. An event-claim guard with §10 ledger, exact event buffer, horizon staging and frozen-history prerequisites exist. A generation-fenced cycle ingress checks claims before shared order allocation, buffer append and ordered delivery. The manual-control producer constructs the three-field redacted event from a caller-verified edge, deduplicates its control-edge-id family and rejects stale-cycle retries. A process-local normalized edge and its manual-event bridge preserve the observation join id/time, and a concrete loss-free queue/SQLite delivery binding exists. | **C1** still needs semantic generation staging/activation and owner-derived Layer-4/5/6/7 declarations beyond `system.health`, full cross-layer consumer inventory/activation, the trusted HA/physical edge-verification boundary, and trusted fresh-intake/gap reporters with matched durable settlement. A concrete event-forwarding failure now invalidates exact stream (or process) continuity, but the source reporters remain unwired. Verify archive restage and undeclared append at the real producer/queue boundary per Layer 0 §13 CA4-159. |

| CA4-160 (`e1fc0ac`): Layer 2 reserves `appliance.cooking_heat_source_active.<id>` as a room-scoped boolean claim. The suffix is the stable Sensor `sensor_id` or Fusion `fusion_id`; a different semantic source takes a new id, and the unsuffixed base is not producible. Layer-4 `cooking` binds one or more distinct exact suffixed anchors in the same room. | Layer-4 activity staging now accepts multiple distinct typed anchors and rejects malformed families, duplicate anchors, wrong rooms and wrong contracts. The semantic static candidate composes those claims with Layer-2 contracts and the shared DAG. Sensor/Fusion staging now enforces the stable producer-id suffix, Room scope and boolean contract; exact claim composition rejects collisions. | **C1** still needs semantic generation activation/evaluation, while this static staging and producer validation are verified. HA entity renames must leave the stable fact type unchanged. Acceptance: Layer 2 §9 and Layer 4 §10 CA4-160. |

The prior `testing/A4_CA4151_COMPLIANCE_REVIEW.md` remains historical
evidence from planning `718d16b`; its open precedence finding is resolved
by CA4-152. Next code block: implement and verify the A4 episode/state
owner against both issues, then connect the frozen cycle view and
checkpoint/confirmation paths. C1's full generation producer and commit
handoff remain a separate implementation block. This reconciliation changed
documentation only; no runtime test, lint, type check, mutation run, push,
merge or deployment is claimed.

## Checkpoint — A4 Recovery episode owner, 2026-10-22

Planning `0ca57a3` Layer 0 §7.1/§13 and CA4-151/152. A pure
`RecoveryEpisodeOwner` now composes the existing availability rule with a
caller-supplied power-evidence event. It gives startup and degraded states
precedence, mints and retains one stable episode ID even when those states
are shown, moves an episode from power/degraded to settling, and permits one
completion only after `normal`; an interrupted evaluation keeps the episode
eligible for the next cycle. The per-cycle path uses O(1) counters and no
registry or disk access. See `testing/A4_RECOVERY_EPISODE.md`. The new test
failed on the missing owner before implementation; focused 8 and full V3
3,183 passed, five selected mutants killed, mypy 120 sources, Ruff and diff
checks passed. Next: derive the power event from fresh intake and matched
first reads, then freeze classification and ID at the cycle barrier. C1 owns
the complete generation-scoped set producer and commit handoff. Full §7.4
target/confirmation reconciliation and HA lifecycle remain incomplete.
No push or merge.

## Checkpoint — A4 recovery cycle intake composition, 2026-10-22

Planning `0ca57a3` Layer 0 §7.1/§13, Layer 2 §§2.5/3. The A4
`RecoveryCycleOwner` now composes a pushed observation set, incremental
availability, matched checkpoint first reads and the episode owner. It
accepts an explicit declared power-Sensor transition event, defers pattern
assessment until startup completes, uses O(1) first-read counts per cycle,
and replaces members/baselines at a committed generation cutover without
discarding an open episode. The pure power rule now permits declared
evidence during startup and shares one count-based decision with the owner.
See `testing/A4_RECOVERY_CYCLE_INTAKE.md`.
Focused 26 and full V3 3,193 passed; five selected mutants killed, mypy
121 sources, Ruff and diff checks passed. Next: freeze the classification
and eligible target baselines at the cycle input barrier, then compose the
checkpoint target/confirmation partitions and immediate triggers. C1 owns
the complete set producer; D2 owns the Layer-5 proposal/confirmation input.
No push or merge.

## Checkpoint — A4 frozen Recovery view, 2026-10-22

Planning `0ca57a3` Layer 0 §7.4/§13. A typed immutable
`FrozenRecoveryView` now validates canonical per-facet authority/value and
target ordering and hashes state, episode and copied baselines. The A4
owner captures classification at a `CycleInputBarrier`, exposing supplied
eligible snapshots only for a normal pending power episode. See
`testing/A4_FROZEN_RECOVERY_VIEW.md`. Focused 30 and full V3 3,205 passed;
four selected mutants killed, mypy 122 sources, Ruff and diff checks passed.
Next: implement the target snapshot checkpoint partition and coalescing,
then the confirmation lifecycle and immediate checkpoint triggers. The
caller-side current authority filter, Layer-4/5 transport and HA live
cycle wiring depend on later C1/D2 integration. No push or merge.

## Checkpoint — A4 recovery target checkpoint, 2026-10-22

Planning `0ca57a3` Layer 0 §§4.1/7.3/7.4. Accepted target snapshots now
coalesce per channel and facet in memory, with 8 KiB envelope enforcement
and generation compatibility filtering. A new SQLite target partition is
replaced atomically with observation entries; the owner stages target-only
changes for the next tick and retries the exact failed snapshot. See
`testing/A4_RECOVERY_TARGET_CHECKPOINT.md`. Focused 61 and full V3 3,217
passed; five selected mutants killed, mypy 123 sources, Ruff/diff passed.
Next: implement the process-local confirmation lifecycle and its durable
checkpoint-owned fields, then immediate confirmation/return-to-normal
writes. C1 and D2 still supply the active generation and Layer-5 proposal
inputs; no live HA or complete A4 claim yet. No push or merge.

## Checkpoint — A4 recovery confirmation lifecycle, 2026-10-22

Planning `0ca57a3` Layer 0 §§5.1.3/7.3/7.4.1/13 and Layer 5 §6.0.
Process-local confirmation now owns request identity, monotonic 24-hour
expiry, two-hour admin escalation, fresh-proposal comparison, restart
invalidation, stable opened/closed occurrences and one pending transition.
The new SQLite audit partition and immediate shared-writer gate commit the
transition before publication or approval dispatch; uncertain writes retry
the exact pending operation. Startup prepares and checks its table/index.
See `testing/A4_RECOVERY_CONFIRMATION.md`. Full V3 3,238 passed; four
selected mutants killed, mypy 126 sources and Ruff V3 lint passed.
Next: compose confirmation and return-to-normal immediate writes with the
current critical-entity snapshot per §7.3, then wire the common verified
response ingress, Layer-5 producer, Layer-6 occurrence consumer and active
HA cycle. The A4 acceptance set is not yet complete. No push or merge.

## Checkpoint — A4 combined immediate checkpoint, 2026-10-22

Planning `0ca57a3` Layer 0 §§7.3/7.4.1. Immediate writes now atomically
commit the current critical-observation snapshot and optional confirmation
transition through the existing RecoveryCheckpointOwner and shared SQLite
writer. Failed transactions retain the exact pending operation; approval
dispatch and opened/closed occurrences appear only after matched settlement.
The immediate path leaves coalesced target changes for the next periodic
tick. A return to `normal` can invoke it without a confirmation transition.
See `testing/A4_IMMEDIATE_RECOVERY_CHECKPOINT.md`. Full V3 3,239 passed;
six selected mutants killed. Next: wire the active HA cycle and producer
ports, shared response ingress and Layer-6 occurrence consumer; verify the
remaining A4 acceptance matrix. No push or merge.

## Checkpoint — A4 generic response ingress, 2026-10-22

Planning `0ca57a3` Layer 0 §§5.1.3/7.4.1/13. A closed generic request
declaration and verified response now support the three initial owners.
Ingress uses a trusted HA authentication callback, both `UserActor` axes,
monotonic deadline, action vocabulary and report deduplication. The A4
confirmation owner consumes only its generic verified owner response.
Matched checkpoint settlement declares or withdraws each request at the
ingress. See `testing/A4_RESPONSE_INGRESS.md`. Full V3 3,246 passed;
nine selected mutants killed. Next: connect actual HA authentication,
Layer-6 occurrence delivery and the active cycle generation/proposal ports;
audit all A4 criteria before declaring completion. No push or merge.

## Checkpoint — A4 runtime resource health measurement, 2026-10-22

Planning `0ca57a3` Layer 0 §9/§13. New immutable capability-explicit
resource and health snapshots, bounded O(1) cycle samples, slow-path
distribution/CPU aggregation and background standard-library cgroup-v2/
portable probe. Nested cgroups use effective ancestor limits; failed refresh
retains the prior complete probe and marks it stale. See
`testing/A4_RUNTIME_RESOURCE_HEALTH.md`. Focused 15 passed, five selected
mutants killed, Ruff/format and mypy 131 sources passed. Full V3: 3,261
passed with a session-local Hypothesis `deadline=None` profile; standard
200 ms deadline produced intermittent timing-only failures in existing
SQLite tests. Next: connect cycle timing and slow-path health publication,
then complete remaining A4 live lifecycle/producer boundaries. No push or
merge.

## Checkpoint — A4 resource health publication, 2026-10-22

Planning `0ca57a3` Layer 0 §§4.6/9 and Layer 8 §10.3. A slow-path publisher
recomputes `BoundedPendingFacts` capacity from the latest capability-explicit
enforceable memory limit and hands the exact immutable snapshot to a Layer-8
projection callback. Failed probes retain their prior limit and project stale
status; absent limits use the 32 MiB floor. See
`testing/A4_RESOURCE_HEALTH_PUBLICATION.md`. Full V3 3,265 passed with the
session-local Hypothesis no-deadline profile; seven selected resource mutants
killed; Ruff and mypy 132 sources passed. Next: connect timing at the actual
meaningful-event to evaluation/commit span, then audit the active A4 recovery
cycle, confirmation and HA boundaries. No push or merge.

## Checkpoint — A4 cycle resource timing boundary, 2026-10-22

Planning `0ca57a3` Layer 0 §9/§13. A HA boundary samples standard-library
monotonic/process clocks once at first meaningful intake and once after
evaluation/result commit; repeated equal-cycle events yield one sample, and
empty/aborted cycles yield none. This is a call port until the active evaluator
exists. See `testing/A4_CYCLE_RESOURCE_TIMING.md`. Focused 11 and full V3
3,269 passed with the session-local Hypothesis no-deadline profile; three
selected mutants killed, Ruff/format and mypy 133 sources passed. Next:
serialize periodic and immediate Recovery checkpoint writes, then complete
active HA generation/proposal/delivery composition. No push or merge.

## Checkpoint — A4 Recovery checkpoint serialization, 2026-10-22

Planning `0ca57a3` Layer 0 §§7.3/7.4.1. The HA 60-second recurrence now
serializes periodic, immediate-normal and confirmation writes through one
lock. Failed periodic snapshots retry exactly before a new immediate write;
failed confirmation writes cannot be settled by a tick or normal transition
without their request owner. Confirmation occurrence is returned only after
matched durable settlement. See
`testing/A4_RECOVERY_CHECKPOINT_SERIALIZATION.md`. Focused recurrence and
confirmation tests passed, full V3 3,273 passed with the session-local
Hypothesis no-deadline profile, four selected mutants killed, Ruff/format and
mypy 133 sources passed. Next: route returned confirmation occurrences to
Layer 6 and Layer 8 with cancellation-safe delivery ownership; connect the
active HA evaluator, C1 observation-set producer and D2 proposal producer.
A4 remains incomplete. No push or merge.

## Checkpoint — A4 checkpoint orderly close, 2026-10-22

The shared checkpoint cadence now rejects new immediate writes during close,
waits for the periodic task and drains the shared write lock before the SQLite
host can close. An active immediate normal/confirmation transaction therefore
settles first. The regression test failed against the prior early return;
focused recurrence 9 and full V3 3,274 passed with the session-local Hypothesis
no-deadline profile. Six selected serialization mutants killed, Ruff/format
and mypy 133 sources passed. Next: compose cancellation-safe Layer-6/Layer-8
occurrence handoff, active HA evaluator and C1/D2 producer boundaries. A4
remains incomplete. No push or merge.

## Checkpoint — A4 live Recovery set cutover, 2026-10-22

Planning `0ca57a3` Layer 0 §§7.1/7.3/7.4 and Layer 2 §2.5. The checkpoint
owner now accepts prepared replacement membership only after its previous
write is settled. It stages new critical entries, retains target snapshots
only for present channels with matching semantic fingerprint and policy, and
atomically replaces the durable partitions on the next tick. See
`testing/A4_LIVE_RECOVERY_SET_CUTOVER.md`. Full V3 3,277 passed using the
session-local Hypothesis no-deadline profile; four selected mutants killed;
Ruff/format and mypy 133 sources passed. Next: produce the complete frozen
set and resolved channel map from C1 staging, then connect that handoff to
the composed-generation commit and active HA cycle. A4 remains incomplete;
no push or merge.

## Checkpoint — C1 Recovery generation handoff for A4, 2026-10-22

Planning `0ca57a3` Layer 2 §§2.5/3/6 and Layer 0 §7.1. A narrow composer
now builds the complete frozen `RecoveryObservationSet` and target-compatible
channel identity map from a staged Sensor candidate and the resolved output
of Actuator staging. It excludes policy `never`, rejects duplicate/mixed
Actuator channels and rejects ambiguous member-key collisions. See
`testing/C1_RECOVERY_GENERATION_HANDOFF.md`. Focused 7 and full V3 3,284
passed with the session-local Hypothesis no-deadline profile; four selected
mutants killed; Ruff/format and mypy 134 sources passed. Next: implement the
full Actuator candidate staging that supplies this resolved channel tuple,
then bind the handoff to the atomic composed-generation activation and A4
cycle owner/checkpoint cutover. A4 is not complete. No push or merge.

## Checkpoint — A4/C1 Recovery generation cutover, 2026-10-22

Planning `0ca57a3` Layer 0 §§7.1/7.3/7.4 and Layer 2 §2.5. A between-cycle
coordinator now validates one C1 handoff and pushes its frozen set to the
Recovery cycle owner, checkpoint owner and target snapshot filter. A pending
checkpoint or mismatched prepared entries aborts before any owner changes.
The checkpoint cutover now uses current coalesced target snapshots, including
updates not yet staged at a periodic tick. See
`testing/A4_C1_RECOVERY_GENERATION_CUTOVER.md`. Focused 14 and full V3 3,287
passed with the session-local Hypothesis no-deadline profile; four selected
mutants killed; Ruff/format and mypy 135 sources passed. Next: bind this
coordinator to the durable composed-generation activation after full Actuator
staging, then connect the active HA evaluation and D2/Layer-6 proposal and
occurrence paths. A4 remains incomplete. No push or merge.

## Checkpoint — A4 immediate target safety after cutover, 2026-10-22

An immediate normal checkpoint after a generation change now writes only the
still-compatible subset of durable targets. Consecutive cutovers cannot
resurrect a previously invalidated target before the next write. Newly staged
targets still wait for the periodic checkpoint. The first regression failed
against the prior code; both temporal cases pass. See the addendum in
`testing/A4_LIVE_RECOVERY_SET_CUTOVER.md`. Focused checkpoint tests 13 and full
V3 3,289 passed with the session-local Hypothesis no-deadline profile; six
selected cutover mutants killed; Ruff lint/format, mypy 135 sources and diff
check passed. Next: bind the generation handoff to the durable composed-
generation activation, then complete active HA evaluation and the Layer-5/
Layer-6 proposal and occurrence path. A4 remains incomplete. No push or merge.

## Checkpoint — A4 committed confirmation handoff, 2026-10-22

The HA checkpoint cadence now retains each successfully settled confirmation
occurrence and optional approved-dispatch token by operation id before normal
return or propagation of a cancelled caller wait. A failed checkpoint retains
neither. The caller can read pending committed items and acknowledge after
consumer handoff; acknowledgment is idempotent. See the addendum in
`testing/A4_RECOVERY_CHECKPOINT_SERIALIZATION.md`. The cancellation regression
failed against the prior cadence; focused recurrence tests 10 and full V3
3,290 passed with the session-local Hypothesis no-deadline profile; eight
selected serialization mutants killed; Ruff lint/format, mypy 135 sources and
diff check passed. Next: connect a durable Layer-6 operation-id outbox and
Layer-8 pending-items consumer, including startup replay, then complete the
active HA evaluator and C1/D2 composition. A4 remains incomplete. No push or
merge.

## Checkpoint — A4 Recovery bootstrap read, 2026-10-22

After its durable process opening, the HA startup runtime can now read all
three Recovery partitions in one read-only worker transaction. It returns an
untrusted `RecoveryBootstrapSnapshot`; no old request becomes actionable by
reading it. See `testing/A4_RECOVERY_BOOTSTRAP_READ.md`. The populated startup
integration test and full V3 3,291 passed with the session-local Hypothesis
no-deadline profile; all 11 HA startup mutants, including three independent
partition omissions, killed; Ruff lint/format, mypy 135 sources and diff check
passed. Next: construct the A4 owners from this snapshot after validating a
composed generation, drop incompatible targets and invalidate pre-restart
requests before exposing new ones. A4 remains incomplete. No push or merge.

## Checkpoint — A4 Recovery bootstrap composition, 2026-10-22

One factory now stages the A4 cycle, target, checkpoint, confirmation and
generation-cutover owners from the durable Recovery trace and a validated C1
handoff. Exact critical set identity retains the baseline without a spurious
write; changed identity makes the checkpoint dirty. Actuator fingerprint/policy
filters restored targets. Prior-run open confirmation records remain audit-only
and are not declared to ingress. See
`testing/A4_RECOVERY_BOOTSTRAP_COMPOSITION.md`. Focused 4 and full V3 3,295
passed with the session-local Hypothesis no-deadline profile; four selected
mutants killed; Ruff lint/format, mypy 136 sources and diff check passed.
Next: durably invalidate pre-restart open requests before any replacement
request, then connect committed occurrences to Layer 6 and Layer 8. The
active composed-generation coordinator and Layer-5 producer are still needed.
A4 remains incomplete. No push or merge.

## Checkpoint — A4 durable prior-run confirmation invalidation, 2026-10-22

The bootstrap owners now close all old open requests through the serialized
immediate checkpoint before the active caller admits a fresh proposal. Failed
writes retain the exact transition for the next call's retry; each successful
transition yields a `closed` occurrence retained by the cadence until consumer
acknowledgment. A two-request restart with one injected failure verifies the
order and durable terminal rows. See the addendum in
`testing/A4_RECOVERY_BOOTSTRAP_COMPOSITION.md`. Focused bootstrap tests 5 and
full V3 3,296 passed with the session-local Hypothesis no-deadline profile;
six selected bootstrap mutants killed; Ruff lint/format, mypy 136 sources and
diff check passed. Next: connect the active composed-generation and evaluator
owners, Layer-5 recovery proposal production, and Layer-6/Layer-8 occurrence
delivery with startup replay. A4 remains incomplete. No push or merge.

## Checkpoint — A4 Recovery cycle boundary, 2026-10-22

An HA boundary now stages bounded critical projections, freezes the cycle's
Recovery view from only settled and cutover-safe targets, and immediately
checkpoints a non-normal to normal transition. A newer unflushed target stays
out of the baseline until the periodic tick. Reconciliation completion
requires the latest exact frozen view and the caller's full result commit.
It rejects a cadence wired to another checkpoint owner. See
`testing/A4_RECOVERY_CYCLE_BOUNDARY.md`. The focused cycle/recurrence gate
passed 11 tests after the final owner guard; full V3 3,297 passed immediately
before that guard, whose focused case and mypy then passed. Four selected
mutants killed; Ruff lint/format, mypy 137 sources and diff check passed.
Next: bind this boundary to the active HA evaluator and composed-generation
commit, then produce Layer-5 Recovery proposals and deliver Layer-6/Layer-8
occurrences. A4 remains incomplete. No push or merge.

## Checkpoint — A4 lazy Recovery baseline read, 2026-10-22

`RecoveryCycleOwner.capture_at_barrier` now accepts a baseline supplier and
invokes it only when the current classification is `normal` with a pending
power episode. The HA boundary passes its settled, cutover-safe target
supplier. Startup, power, degraded, settling and later normal cycles therefore
avoid target traversal. See the addendum in
`testing/A4_RECOVERY_CYCLE_BOUNDARY.md`. Focused 2 and full V3 3,298 passed
with the session-local Hypothesis no-deadline profile; five selected cycle
mutants killed; Ruff lint/format, mypy 137 sources and diff check passed.
Next: compose this boundary with the active HA evaluator and Layer-5 policy,
then finish composed-generation activation and Layer-6/Layer-8 delivery.
A4 remains incomplete. No push or merge.

## Checkpoint — A4 Recovery cadence in orderly stop, 2026-10-23

`HAOrderlyStop.begin` now awaits the Recovery checkpoint recurrence close
after intake and clock quiescence and before the producer accounting freeze.
`HAStartupRuntime.orderly_stop` requires and forwards this port. The active
caller must supply `HARecoveryCheckpointRecurrence.aclose`, which already
drains periodic and immediate writes. The ordering regression and selected
skip-port mutant pass; all six orderly-stop mutants are killed. Full V3
3,298 passed with the session-local Hypothesis no-deadline profile; Ruff
lint/format and mypy 137 sources passed. See
`testing/A4_HA_ORDERLY_STOP.md`. A4 closure audit continues. No push or merge.

## Checkpoint — A4 Recovery reconciliation generation fence, 2026-10-23

`HARecoveryCycle` records the observation set of its latest frozen view and
refuses reconciliation completion after the cycle or checkpoint owner changes
sets. A new regression first failed on the prior code, which completed a
prior-generation episode after cutover. The final test checks either owner
changing alone and both changing; focused 4 and full V3 3,301 passed with the
session-local Hypothesis no-deadline profile. All six selected Recovery-cycle
mutants killed; Ruff lint/format, mypy 137 sources and diff check passed.
See `testing/A4_RECOVERY_CYCLE_BOUNDARY.md`. A4 mechanism closure audit is next.
No push or merge.

## Checkpoint — A4 Phase-A mechanism closure, 2026-10-23

Audited the isolated A4 result and acceptance conditions against planning
`0ca57a3`, Layer 0 §§3.5/4.1/4.4/7–9/13 and Layer 2 §§2.5/3. The evidence
matrix in `testing/A4_MECHANISM_CLOSURE.md` maps cycle generation and prior
view, crash/clock gaps, clean-marker and real process-kill cases, Recovery,
drain/stop, and worker-only SQLite I/O to implemented owners and tests. A4's
Phase-A mechanism scope is complete; `DEVELOPMENT_PLAN.md` is marked
accordingly. This docs-only closure ran `git diff --check`; its underlying
final code gate was 3,301 V3 tests, six Recovery-cycle mutants killed, Ruff
lint/format and mypy 137 sources. A1's complete producer inventory still
blocks M1 as a whole. B1/C1/C3/D1 must provide active HA inputs and
generation/producer proofs; phase D owns Layer-5/6 actions and delivery.
Next work: resume A1's authentic admission and complete inventory, then
continue the plan's dependency order. No push or merge.

## Checkpoint — B1 pure Sensor assessment, 2026-10-23

Added `runtime/sensor_assessment.py` to apply staged interpretation, HA
`last_reported` age, quantitative live unit, canonical numeric bounds and
metadata drift to one extracted input. Missing or invalid readings are
unavailable with no confidence; valid readings use declared reliability.
A large positive age window regression failed first on a `timedelta`
overflow and now passes. `testing/B1_SENSOR_ASSESSMENT.md` records the five
methods. Focused 15 and full V3 3,316 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; five selected mutants killed;
Ruff lint/format, mypy 138 sources and diff check passed. The HA adapter,
actual State objects, generation authority, fact admission and live lab test
remain B1 work. A1 complete producer authority still waits C3/D1. Next:
connect this assessment to one HA State/attribute/calendar extraction and
fact construction, then run the isolated V3 lab probe. No push or merge.

## Checkpoint — B1 HA Sensor reader, 2026-10-23

Added `adapters/ha/sensor_reader.py` to extract one current in-memory HA
State/attribute or ready pre-DAG calendar value for each staged Sensor and
pass report time/unit/class metadata to the pure assessment. Missing and
unavailable sources fail closed; a present null attribute reaches
interpretation. A new regression first failed at import before the adapter
existed. Focused 7 and full V3 3,323 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; all five selected mutants
killed; Ruff lint/format, mypy 139 sources and diff check passed. Evidence:
`testing/B1_HA_SENSOR_READER.md`. Tests used protocol-compatible State
doubles; actual HA State objects, fact construction/admission and the lab
probe remain. Next: connect the active Sensor source/`HouseFact` boundary,
then probe actual State objects in the isolated V3 lab. No push or merge.

## Checkpoint — B1 Sensor fact admission and isolated HA probe, 2026-10-23

Added `adapters/ha/sensor_admission.py` and a read-only fixed-source producer
registration view. The admission boundary matches Sensor identity and the
captured generation before reading, sends the assessed semantic value to
`StateAcceptanceCoordinator`, forwards each accepted transition inline and
blocks further admission on any failure. Corrected the assessment to unwrap
`PreparedPayload`; its new regression first failed because the fact value
was an envelope. Focused Sensor admission/assessment 23 and full V3 3,335
passed with seed 3145 and the session-local Hypothesis no-deadline profile;
12 selected mutants killed; Ruff lint/format and mypy 140 sources passed.
Evidence: `testing/B1_SENSOR_ADMISSION.md`. Restarted only the isolated V3
HA 2026.6.3 container; logs showed `HEIMA_V3_LAB_SENSOR_ASSESSMENT_PASS` and
`HEIMA_V3_LAB_SENSOR_FACT_PASS` with real HA State objects. The lab probe used
an ephemeral candidate generation and did not activate a manifest or close a
gap. B1 still needs the active calendar source and D1 queue/inventory wiring;
C1/C2/C3 must provide real composed generations. Next: complete the B1
calendar source and then advance C1 staging while preserving A1's fail-closed
inventory. No push or merge.

## Checkpoint — B1 calendar timeline core, 2026-10-23

Added `runtime/calendar_timeline.py` for per-entity ready/failed snapshots,
UTC timed and HA-local all-day normalization, per-event diagnostics,
half-open active reads and exact-horizon upcoming reads. An invalid event
does not poison usable siblings, and a failed refresh exposes no old
windows. Evidence: `testing/B1_CALENDAR_TIMELINE.md`. Focused 8 and full
V3 3,343 passed with seed 3145 and the session-local Hypothesis no-deadline
profile; five selected mutants killed; Ruff lint/format, mypy 141 sources
and diff check passed. No provider I/O or live calendar probe ran in this
block. Next: bind a ready timeline snapshot to the Sensor reader, then
implement the asynchronous HA provider refresh and boundary scheduling.
No push or merge.

## Checkpoint — B1 frozen calendar Sensor view, 2026-10-23

Added `adapters/ha/calendar_sensor_view.py` to capture declared calendars'
ready/failed `active_now` inputs at one cycle boundary. A reader integration
test proves a staged calendar Sensor uses this frozen input without HA State
lookup and keeps the captured value after provider failure. Focused 5 and
full V3 3,348 passed with seed 3145 and the session-local Hypothesis
no-deadline profile; three selected mutants killed; Ruff lint/format, mypy
142 sources and diff check passed. Evidence:
`testing/B1_CALENDAR_SENSOR_VIEW.md`. Next: implement the asynchronous HA
calendar provider refresh and boundary scheduling; no complete B1 intake or
active manifest is claimed. No push or merge.

## Checkpoint — B1 HA calendar provider extraction, 2026-10-23

Added `adapters/ha/calendar_provider.py` for asynchronous
`calendar.get_events` calls and strict per-entity response extraction into
`CalendarTimeline`. Inspected the isolated HA 2026.6.3 calendar service
implementation directly for its current signature and ISO output. A malformed
event yields a diagnostic without losing siblings; service/response failure
clears the previous usable snapshot. Focused 8 and full V3 3,356 passed with
seed 3145 and the session-local Hypothesis no-deadline profile; three selected
mutants killed; Ruff lint/format, mypy 143 sources and diff check passed.
Evidence: `testing/B1_HA_CALENDAR_PROVIDER.md`. Next: asynchronous
change/boundary scheduling, live calendar entity probe and active generation
composition. No push or merge.

## Checkpoint — B1 calendar refresh lifecycle and live probe, 2026-10-23

Added per-entity refresh planning and HA lifecycle adapters, including
startup fetch before change notification, serialized provider calls, known
boundary/prefetch timers, state-change refresh and orderly close. An isolated
HA 2026.6.3 `CalendarEntity` served a live `calendar.get_events` response;
the staged Sensor classified its active event and a state-change event caused
a second refresh. The first lab run exposed a thread-unsafe probe callback;
that callback and the production timer/change callbacks are now HA loop
callbacks. The latest lab log shows `HEIMA_V3_LAB_CALENDAR_SENSOR_PASS` with
no new thread-safety error. Focused 15 and full V3 3,371 passed with seed
3145 and the session-local Hypothesis no-deadline profile; three selected
mutants killed; Ruff lint/format, mypy 146 sources and diff check passed.
Evidence: `testing/B1_CALENDAR_REFRESH_LIFECYCLE.md`. B1 extraction now
crosses HA for State, attribute and calendar; C1/D1 must supply active
generation, complete intake and producer accounting. No push or merge.

## Checkpoint — C1 Actuator candidate inventory, 2026-10-23

Added `runtime/actuator_staging.py` for endpoint/Location/Opening ownership,
exterior exposure, effective name and supplied core-channel binding checks.
Its immutable candidate emits sorted `ResolvedRecoveryChannel` records with
an execution semantic fingerprint; a test composes those directly into the
CA4-151/152 Recovery set. Focused 14 and full V3 3,385 passed with seed 3145
and the session-local Hypothesis no-deadline profile; four selected mutants
killed; Ruff lint/format, mypy 147 sources and diff check passed. Evidence:
`testing/C1_ACTUATOR_CANDIDATE.md`. This is not a full installed core binding
registry or an active C1 generation. Next: Fusion staging and cross-registry
composition, then the C2/C3/D1 gates. No push or merge.

## Checkpoint — C1 Fusion dependency candidate, 2026-10-23

Added `runtime/fusion_staging.py` to resolve Sensor and non-formula Fusion
state claims, strategy structure, source/destination coverage and one
deterministic current-cycle DAG order. Unknown inputs, output collisions,
cycles, invalid quorum bounds and temporal/formula inputs without a core
binding fail closed. Focused 6 and full V3 3,391 passed with seed 3145 and
the session-local Hypothesis no-deadline profile; four selected mutants
killed; Ruff lint/format, mypy 148 sources and diff check passed. Evidence:
`testing/C1_FUSION_DEPENDENCY_CANDIDATE.md`. Next: formula registry,
stability summaries, real Fusion evaluation and full C1 generation
composition. No push or merge.

## Checkpoint — C1 Fusion stability path summaries, 2026-10-23

Added symmetric and directional `FusionRule.stability` validation and
immutable cumulative delay/path summaries after DAG ordering. Tests cover
instant-on with a 120+60-second false path, symmetric dwell and deterministic
tied paths. Focused Fusion 9 and full V3 3,394 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; six selected Fusion mutants
killed; Ruff lint/format, mypy 148 sources and diff check passed. Evidence:
`testing/C1_FUSION_STABILITY_PATHS.md`. Runtime dwell/grace, formulas and
complete C1 composition remain. No push or merge.

## Checkpoint — C1 Actuator live-name correction, 2026-10-23

Corrected `stage_actuators` so only administrator-supplied explicit names
participate in within-Location uniqueness. A live HA fallback name remains
render-time metadata and may change after staging. The new regression would
have failed under the earlier check; focused Actuator 15 and full V3 3,395
passed with seed 3145 and the session-local Hypothesis no-deadline profile;
four existing selected mutants killed; Ruff lint/format, mypy 148 sources
and diff check passed. Updated `testing/C1_ACTUATOR_CANDIDATE.md`. Next:
continue Formula registration and C1 composition. No push or merge.

## Checkpoint — C1 core Formula registry boundary, 2026-10-23

Added `runtime/formula_registry.py` for bootstrap-only registrations,
immutable resolution, confidence-mode metadata and bounded deep-frozen
configuration before formula compilation. Focused 10 and full V3 3,405
passed with seed 3145 and the session-local Hypothesis no-deadline profile;
three selected mutants killed; Ruff lint/format, mypy 149 sources and diff
check passed. Evidence: `testing/C1_FORMULA_REGISTRY_CORE.md`. Next:
integrate formula binding with Fusion staging and implement the required
closed core formulas. No active generation is claimed. No push or merge.

## Checkpoint — C1 Formula/Fusion staging binding, 2026-10-23

`FormulaStrategy` now freezes configuration at construction. Fusion staging
resolves the frozen core formula, checks its available-input floor, runs the
pure compiler and binding validator, and stores the versioned canonical
configuration plus resolved plan. Only the validator's exact positions can
read previous-cycle self-memory, and every such reference must equal the
rule's own output. The core-declared first-input destination exception is
checked separately from the ordinary join rule. Previous-cycle inputs make
no DAG edge or cumulative stability path. Focused 23 and full V3 3,409 passed
with seed 3145 and the session-local Hypothesis no-deadline profile; nine
selected Fusion mutants killed; Ruff, mypy 149 sources and diff check passed.
Evidence: `testing/C1_FORMULA_FUSION_BINDING.md`. Next: implement required
closed core formulas and runtime Fusion evaluator, then compose full C1
generation. No active generation is claimed. No push or merge.

## Checkpoint — C1 Formula result boundary, 2026-10-23

Added pure `evaluate_formula_result` to call a staged core Formula only after
its available-input floor is met, with all declared facts in order. It
validates result variant and mode, confidence population or inherited source,
and Layer-1 value shape; invalid results and compute failures yield an
unavailable result marked for a producer diagnostic. Focused tests and full
V3 3,425 passed with seed 3145 and the session-local Hypothesis no-deadline
profile; six selected Formula mutants killed; Ruff lint/format, mypy 149
sources and diff check passed. Evidence:
`testing/C1_FORMULA_RESULT_BOUNDARY.md`. Next: typed numeric claims and core
formula definitions, then Fusion cycle execution and generation composition.
No active generation is claimed. No push or merge.

## Checkpoint — C1 generic Fusion evaluation, 2026-10-23

Added pure same-cycle evaluation for Direct, Precedence, Unanimity and
WeightedQuorum. It consumes ordered resolved facts, excludes unavailable
members, checks boolean vote types, applies the declared availability floors
and confidence rules, and preserves the quorum's absolute threshold even
when availability shrinks. Focused 6 and full V3 3,431 passed with seed
3145 and the session-local Hypothesis no-deadline profile; five selected
mutants killed; Ruff lint/format, mypy 150 sources and diff check passed.
Evidence: `testing/C1_GENERIC_FUSION_EVALUATION.md`. Next: integrate
versioned Formula execution and stability into the full Fusion cycle, then
complete core formulas and C1 generation composition. No active generation
is claimed. No push or merge.

## Checkpoint — C1 Fusion source-route fingerprint, 2026-10-23

Added pure SHA-256/RFC-8785 route identity for staged Fusion inputs. Direct
and Precedence include only their selected available source; Unanimity,
WeightedQuorum and Formula include all available inputs in canonical FactRef
order. The projection includes each source's stable fingerprint and excludes
values, confidence, time, evidence and correlation ids. Focused 6 and full
V3 3,437 passed with seed 3145 and the session-local Hypothesis no-deadline
profile; four selected mutants killed; Ruff lint/format, mypy 151 sources
and diff check passed. Evidence: `testing/C1_FUSION_ROUTE_FINGERPRINT.md`.
Next: bind this route to analyzer `HouseFact` emission and complete Fusion
stability/formula cycle, then C1 generation composition. No active generation
is claimed. No push or merge.

## Checkpoint — Layer-1 central confidence correction, 2026-10-23

Reviewing Fusion fact emission exposed a contract mismatch: generic Fusion
and Formula result boundaries computed standardized confidence locally.
Added Layer-1 categorical, continuous and combined confidence functions
with closed validation, and changed both callers to use them. Focused 36
and full V3 3,441 passed with seed 3145 and the session-local Hypothesis
no-deadline profile; three new confidence mutants and all existing Fusion/
Formula selected mutants killed; Ruff lint/format, mypy 152 sources and diff
check passed. Evidence: `testing/L1_CENTRAL_CONFIDENCE.md`. Next: variable
route analyzer `HouseFact` emission, then full Fusion cycle and C1 generation
composition. No active generation is claimed. No push or merge.

## Checkpoint — C1 variable-route analyzer producer, 2026-10-23

Extended the prepared state-producer generation with separate, immutable
variable-route analyzer registrations. Its bound port requires the exact
installed generation before and after `HouseFact` construction, copies the
staged analyzer identity, and accepts only a lowercase SHA-256 route digest
from the Fusion evaluator. Fixed-route and variable-route registrations
cannot claim the same state key. Focused 28 and full V3 3,446 passed with
seed 3145 and the session-local Hypothesis no-deadline profile; three new
and 13 existing state-producer mutants killed; Ruff lint/format, mypy 152
sources and diff check passed. Evidence:
`testing/C1_VARIABLE_ROUTE_PRODUCER.md`. Next: assemble Fusion cycle
evaluation and generation composition so this port is bound from authentic
C1 claims. No active generation is claimed. No push or merge.

## Checkpoint — C1 single Fusion fact composition, 2026-10-23

Added `build_fusion_fact` to join a staged rule's resolved ordered inputs,
generic or matching versioned Formula result, stable route fingerprint and
generation-fenced variable analyzer port. It verifies the staged producer id,
output claim, formula id/version/configuration and input addresses before
building the ordinary `HouseFact`. Ordinary unavailability and producer
contract violations remain distinct for Layer-0 diagnostics. Focused 10 and
full V3 3,451 passed with seed 3145 and the session-local Hypothesis
no-deadline profile; three selected mutants killed; Ruff lint/format, mypy
153 sources and diff check passed. Evidence:
`testing/C1_FUSION_FACT_COMPOSITION.md`. Next: Fusion stability/grace owner,
then the complete DAG cycle and C1 generation composition. The numeric
Formula validator's unit-claim context remains a planning-contract question.
No active generation is claimed. No push or merge.

## Checkpoint — C1 Fusion stability runtime core, 2026-10-23

Added pure ephemeral `FusionStabilityState` transitions and deadline tokens
for symmetric or directional dwell and bounded unavailability grace. Raw
candidate unavailability cancels pending dwell; repeated values retain their
original due time; stale generation/token callbacks are inert; a valid due
uses the latest recomputed candidate. Same-value confidence or source-route
changes commit immediately by complete `FactChangeFingerprint`, while
canonical value identity keeps boolean `True` distinct from numeric `1`.
Focused 8 and full V3 3,459 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; four selected mutants killed; Ruff
lint/format, mypy 154 sources and diff check passed. Evidence:
`testing/C1_FUSION_STABILITY_RUNTIME.md`. Next: bind deadlines to Layer-0
elapsed `AtJob` and complete the DAG cycle owner. Numeric Formula unit-claim
validation remains a planning-contract question; the user requested a Claude
analysis prompt and explicitly kept planning read-only. No active generation
is claimed. No push or merge.

## Checkpoint — C1 Fusion elapsed AtJob adapter, 2026-10-23

Added a planner/adapter from one Fusion dwell or grace deadline intent to a
Layer-0 `AtJob(basis="elapsed")` keyed by fusion id. It derives due time from
the paired execution clock, cancels superseded arms, passes the exact captured
token/generation to the owner callback, and returns unrepresentable deadlines
without leaving a timer armed. Focused 6 and full V3 3,465 passed with seed
3145 and the session-local Hypothesis no-deadline profile; three selected
mutants killed; Ruff lint/format, mypy 155 sources and diff check passed.
Evidence: `testing/C1_FUSION_DEADLINE_ATJOB.md`. Next: complete the owner
that recomputes a targeted rule and its DAG dependents on callback, then
compose the active C1 generation. Numeric Formula unit-claim validation
still awaits the planning decision; the planning worktree was not changed.
No active generation is claimed. No push or merge.

## Checkpoint — C1 Fusion targeted DAG order, 2026-10-23

Added immutable `FusionCandidate.recompute_order_by_id` at staging. Each
entry contains the root rule and every same-cycle dependent in the existing
topological order, deduplicating diamond paths and excluding independent
rules. Validated `previous_cycle` self-memory contributes no edge. Focused
Fusion staging 15 and full V3 3,467 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; three selected mutants killed; Ruff
lint/format, mypy 155 sources and diff check passed. Evidence:
`testing/C1_FUSION_TARGETED_DAG_ORDER.md`. Next: connect the deadline
callback to fresh in-memory input resolution, stability decisions and this
targeted order, then compose the active C1 generation. Numeric Formula
unit-claim validation awaits the user's external spec analysis. Planning
`0ca57a3` was read only. No active generation is claimed. No push or merge.

## Checkpoint — C1 variable-route state admission, 2026-10-23

Added `StateAcceptanceCoordinator.accept_variable` for a bound analyzer port
with an evaluated route digest. Fixed and variable producers now share the
same diagnostic, complete fingerprint, live-index and append-order step;
the active generation is checked before build and after diagnostics. Focused
state acceptance 42 and full V3 3,471 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; three selected mutants killed;
Ruff lint/format, mypy 155 sources and diff check passed. Evidence:
`testing/C1_VARIABLE_ROUTE_ADMISSION.md`. Next: connect fresh in-memory Fusion
input resolution, targeted DAG order, stability decisions and variable-route
admission under one cycle lease. Numeric Formula unit-claim validation still
awaits the external contract analysis. Planning `0ca57a3` was read only.
No active generation is claimed. No push or merge.

## Checkpoint — C1 Fusion input resolution, 2026-10-23

Added `runtime/fusion_inputs.py` to resolve configured input positions from
separate current and sealed previous-cycle in-memory read ports, using a
trusted unavailable-fact fallback only when a read is absent. It rejects
nonself/nonformula temporal refs and wrong or available fallback facts;
no fallback is published. Focused 6 and full V3 3,477 passed with seed 3145
and the session-local Hypothesis no-deadline profile; three selected mutants
killed; Ruff lint/format, mypy 156 sources and diff check passed. Evidence:
`testing/C1_FUSION_INPUT_RESOLUTION.md`. Next: bind the three read/fallback
ports to actual cycle views and staged producers, then connect targeted DAG
order, stability and variable-route admission. Numeric Formula unit-claim
validation awaits the external analysis. Planning `0ca57a3` was read only.
No active generation is claimed. No push or merge.

## Checkpoint — C1 Fusion live input views, 2026-10-23

Added `state_identity_key` to construct a validated exact state lookup key
without building a fact. `resolve_fusion_from_live_state` now binds Fusion's
current refs to the coordinator's live index and self-memory refs to a sealed
`PreviousCycleSnapshot`, with declared-key checking and a caller-owned
unavailable fallback. Focused contract/input tests 60 and full V3 3,480
passed with seed 3145 and the session-local Hypothesis no-deadline profile;
three selected mutants killed; Ruff lint/format, mypy 156 sources and diff
check passed. Evidence: `testing/C1_FUSION_LIVE_INPUT_VIEWS.md`. Next: bind
unavailable fallbacks to authentic staged producer ports, then execute the
Fusion DAG and timer callbacks under one cycle lease. Numeric Formula
unit-claim validation awaits the external analysis. Planning `0ca57a3`
was read only. No active generation is claimed. No push or merge.

## Checkpoint — C1 Fusion unavailable input fallback, 2026-10-23

Added `runtime/fusion_unavailable.py`: an absent `FactRef` is materialized
only for evaluation through its matching Sensor fixed-source or Fusion
variable-route producer, with an exact expected/installed-generation fence.
The resulting fact has unavailable confidence/value, a canonical empty route
for Fusion, and is never admitted to live state. Focused 5 and full V3 3,485
passed with seed 3145 and the session-local Hypothesis no-deadline profile;
three selected mutants killed; Ruff lint/format, mypy 157 sources and diff
check passed. Evidence: `testing/C1_FUSION_UNAVAILABLE_FALLBACK.md`. Next:
compose these input views, authentic fallback, Fusion evaluation, stability
and variable-route state admission into a cycle DAG owner and targeted
deadline callback. Numeric Formula unit-claim validation awaits the external
analysis. Planning `0ca57a3` was read only. No active generation is claimed.
No push or merge.

## Checkpoint — C1 Fusion rule step, 2026-10-23

Added `runtime/fusion_step.py` to prepare one Fusion rule from current and
sealed prior views with authentic missing-input fallbacks, a versioned
Formula binding when present, a generation-fenced analyzer candidate and an
ephemeral stability decision against the last accepted output. Stale
callback token/generation exits before recomputation. Focused 6 and full
V3 3,491 passed with seed 3145 and the session-local Hypothesis no-deadline
profile; three selected mutants killed; Ruff lint/format, mypy 158 sources
and diff check passed. Evidence: `testing/C1_FUSION_RULE_STEP.md`. Next:
apply steps serially in the staged DAG order, arm/cancel deadlines and
admit/forward committed results under one cycle lease. Numeric Formula
unit-claim validation awaits external analysis. Planning `0ca57a3` was
read only. No active generation is claimed. No push or merge.

## Checkpoint — C1 Fusion deadline settlement, 2026-10-23

Added `FusionDeadlineSettlement` and `settle_fusion_deadline_decision` so an
unrepresentable replacement cancels the withdrawn old timer and returns no
pending runtime state while preserving the monotonic token counter. A
representable arm retains the exact proposed state. The existing adapter
cancellation order was confirmed correct; no cancellation behavior changed.
Focused 8 and full V3 3,493 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; three selected mutants killed; Ruff
lint/format, mypy 158 sources and diff check passed. Evidence:
`testing/C1_FUSION_DEADLINE_SETTLEMENT.md`. Next: apply Fusion rule steps
serially in staged DAG order and feed deadline settlement, state admission and
forwarding back into the cycle owner. Numeric Formula unit-claim validation
awaits external analysis. Planning `0ca57a3` was read only. No active
generation is claimed. No push or merge.

## Checkpoint — C1 Fusion cycle DAG owner, 2026-10-23

Added `FusionCycleOwner` with staged producer-port checks, an intake-barrier
guard, serial full-DAG admission/inline forwarding, elapsed deadline
settlement and generation/token-fenced callback recomputation of only the
root and descendants from fresh input. If a Sensor becomes unavailable
before a dwell callback, the candidate is withdrawn and unavailable output
is propagated. Focused 7 and full V3 3,500 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; three selected mutants killed;
Ruff lint/format, mypy 159 sources and diff check passed. Evidence:
`testing/C1_FUSION_CYCLE_OWNER.md`. Next: connect deadline delivery to a
`Layer01CycleRunner` lease, then assemble the full C1 generation. Numeric
Formula unit-claim validation awaits the user's external spec analysis.
Planning `0ca57a3` was read only. No active generation is claimed. No push
or merge.

## Checkpoint — C1 Fusion deadline cycle lease, 2026-10-23

Added `run_fusion_deadline_cycle` to deliver a Fusion elapsed callback under
one `Layer01CycleRunner` lease. It captures the deadline-only intake barrier,
recomputes the checked root and descendants, then seals final declared state
facts from the runner's own coordinator; errors abort without sealing. Focused
Fusion/runner 16 and full V3 3,502 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; three selected mutants killed; Ruff
lint/format, mypy 160 sources and diff check passed. Evidence:
`testing/C1_FUSION_DEADLINE_CYCLE.md`. Next: wire the HA deadline port and
compose a complete C1 generation. Numeric Formula unit-claim validation
awaits the user's external spec analysis. Planning `0ca57a3` was read only.
No active generation is claimed. No push or merge.

## Checkpoint — C1 physical-evidence configuration compiler, 2026-10-23

Added an exact-field compiler for the core `physical_evidence.weighted_evidence`
configuration. It freezes detached typed bindings and rejects invalid indices,
roles, false requirements, weights, thresholds and overflowing totals.
Focused 14 and full V3 3,516 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; three selected mutants killed; Ruff
lint/format, mypy 161 sources and diff check passed. Evidence:
`testing/C1_PHYSICAL_EVIDENCE_CONFIG.md`. Next: resolve Sensor evidence
profiles in `validate_binding`, then implement correlated-group computation
and core registration. Numeric Formula unit-claim validation awaits the user's
external spec analysis. Planning `0ca57a3` was read only. No active generation
is claimed. No push or merge.

## Checkpoint — C1 physical-evidence computation, 2026-10-23

Added pure correlated-group voting for the typed physical-evidence Formula
plan. Available non-booleans become contract violations through the common
result boundary; conflicted groups contribute no vote; the primary/immediate
true path and required-for-false groups follow Layer 2 §5.3. Focused 19 and
full V3 3,521 passed with seed 3145 and the session-local Hypothesis
no-deadline profile; three selected mutants killed; Ruff lint/format, mypy
161 sources and diff check passed. Evidence:
`testing/C1_PHYSICAL_EVIDENCE_COMPUTE.md`. Next: staged Sensor profile
binding and core registration, then full C1 composition. The
`validate_binding` claim-context signature awaits the user's external spec
analysis. Planning `0ca57a3` was read only. No active generation is claimed.
No push or merge.

## Checkpoint — C1 Person candidate, 2026-10-23

Added immutable `Person` classification staging from committed role and user
links against frozen HA person/user registry id snapshots. Empty, missing or
duplicate references reject the whole candidate; unclassified HA persons do
not enter the map. Focused 8 and full V3 3,529 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; three selected mutants killed;
Ruff lint/format, mypy 162 sources and diff check passed. Evidence:
`testing/C1_PERSON_CANDIDATE.md`. Next: derive Person Sensor evidence and
tracked-resident household presence, then include them in full C1 composition.
The Formula `validate_binding` context question awaits the user's external
spec analysis. Planning `0ca57a3` was read only. No active generation is
claimed. No push or merge.

## Checkpoint — C1 declared-context calendar candidate, 2026-10-23

Added immutable staged sources for `household.guest_stay` and
`household.planned_absence`, each with its own single-category classifier,
plus validated guest-room defaults. Unknown HA calendars/Rooms, duplicate
fact sources and malformed keyword/calendar inventories are rejected.
Focused 8 and full V3 3,537 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; three selected mutants killed; Ruff
lint/format, mypy 163 sources and diff check passed. Evidence:
`testing/C1_DECLARED_CONTEXT_CANDIDATE.md`. Next: Layer-0 calendar view
requirements and runtime union policies, then full C1 composition. Formula
validator claim-context decision awaits the user's external spec analysis.
Planning `0ca57a3` was read only. No active generation is claimed. No push
or merge.

## Checkpoint — C1 declared calendar view requirements, 2026-10-23

Added the `CalendarViewRequirement` contract and one staged requirement per
declared-context category/calendar pair. Guest stay receives an exact one-hour
horizon, planned absence 14 days; identical calendars remain independent
across categories. Focused 9 and full V3 3,538 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; two selected mutants killed;
Ruff lint/format, mypy 164 sources and diff check passed. Evidence:
`testing/C1_DECLARED_CALENDAR_REQUIREMENTS.md`. Next: frozen calendar view
and declared-context runtime policies, then full C1 composition. Formula
validator claim-context decision awaits the user's external spec analysis.
Planning `0ca57a3` was read only. No active generation is claimed. No push
or merge.

## Checkpoint — C1 frozen calendar view, 2026-10-23

Added frozen active/upcoming calendar reads keyed by staged requirement id
at one `CycleInputBarrier`, with a canonical results fingerprint and no HA
I/O. The cache now records completion of its first refresh attempt per
entity; a later failed read remains failed in the frozen view, while a
pre-refresh view is rejected. Focused frozen-view/timeline 12 and full V3
3,542 passed with seed 3145 and the session-local Hypothesis no-deadline
profile; three selected mutants killed; Ruff lint/format, mypy 165 sources
and diff check passed. Evidence: `testing/C1_FROZEN_CALENDAR_VIEW.md`. Next:
attach this view at the live intake barrier and implement declared-context
result policies, then full C1 composition. Formula validator claim-context
decision awaits the user's external spec analysis. Planning `0ca57a3` was
read only. No active generation is claimed. No push or merge.

## Checkpoint — C1 calendar view under cycle lease, 2026-10-23

Added `Layer01CycleRunner.frozen_calendar_view` so staged calendar views
require the exact active lease and its previously captured intake barrier.
Focused runner/view 12 and full V3 3,543 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; two selected mutants killed;
Ruff lint/format, mypy 165 sources and diff check passed. A stale generated
`.pyc` from the temporary mutation probe caused one false full-suite
failure; clearing those bytecode files and rerunning gave 3,543 passes.
Evidence: `testing/C1_CALENDAR_VIEW_CYCLE_LEASE.md`. Next: declared-context
result policies and full C1 composition. Formula validator claim-context
decision awaits the user's external spec analysis. Planning `0ca57a3` was
read only. No active generation is claimed. No push or merge.

## Checkpoint — C1 guest-stay evaluation, 2026-10-23

Added pure `household.guest_stay` evaluation over frozen active calendar
windows and active panel declarations. The value unions canonical room ids
and drops Rooms removed by the current generation; a failed configured
calendar yields unavailable unless a panel declaration is active. Focused
guest-stay/context 16 and full V3 3,550 passed with seed 3145 and the
session-local Hypothesis no-deadline profile; three selected mutants killed;
Ruff lint/format, mypy 166 sources and diff check passed. Evidence:
`testing/C1_GUEST_STAY_EVALUATION.md`. Next: planned-absence union policy,
declaration command/save authority and full C1 composition. Formula validator
claim-context decision awaits the user's external spec analysis. Planning
`0ca57a3` was read only. No active generation is claimed. No push or merge.

## Checkpoint — C1 planned-absence evaluation, 2026-10-23

Added pure `household.planned_absence` evaluation from frozen active/upcoming
calendar windows and current panel declarations. Exact duplicates collapse,
adjacent or overlapping intervals coalesce, and an active interval ending
beyond 14 days is capped with its explicit flag. Any configured calendar
failure yields unavailable. Focused planned-absence/guest-stay 13 and full
V3 3,556 passed with seed 3145 and the session-local Hypothesis no-deadline
profile; three selected mutants killed; Ruff lint/format, mypy 167 sources
and diff check passed. Evidence: `testing/C1_PLANNED_ABSENCE_EVALUATION.md`.
Next: declaration persistence/authority and full C1 cycle/generation
integration. Formula validator claim-context decision awaits the user's
external spec analysis. Planning `0ca57a3` was read only. No active
generation is claimed. No push or merge.

## Checkpoint — C1 Person-derived producers, 2026-10-23

Added core Person state interpretation, frozen HA source snapshots, one casa
Sensor per classified Person, and a generated household-presence Fusion over
tracked residents only. The zero-tracked case reserves the household claim
without an invalid empty rule. Admin Sensors/Fusions cannot claim core person
evidence or household presence; casa physical evidence rejects identity
trackers. Focused 29 and full V3 3,585 passed, seed 3145, with two benign
rewrite warnings. Three selected mutants killed; Ruff lint/format (changed
standalone files), mypy 169 sources and diff check passed. Evidence:
`testing/C1_PERSON_PRODUCERS.md`. Next: emit the no-tracked unavailable fact
at activation and wire HA Person registry snapshots into the complete C1
composer. Numeric Formula claim-context decision awaits Claude. Planning
`0ca57a3` remained read only. No active generation is claimed. No push/merge.

## Checkpoint — C1 initial unavailable household presence, 2026-10-23

The zero-tracked Person plan now exposes its fixed state claim and a builder
that requires the exact installed-generation producer with system provenance.
It returns a null/unavailable `presence.household` fact and an internal
`no_tracked_resident` diagnostic. The lifecycle owner still must call it once
at activation, admit the fact and publish the diagnostic. Focused Person tests
30 and full V3 3,586 passed, seed 3145, with two benign rewrite warnings.
Two selected mutants killed; Ruff lint/format, mypy 169 sources and diff check
passed. Evidence: `testing/C1_INITIAL_UNAVAILABLE_PRESENCE.md`. Next: wire
this activation handoff and HA Person registry snapshots into full C1
composition, then continue independent declaration command/persistence work.
Numeric Formula claim-context decision awaits Claude. Planning `0ca57a3`
remained read only. No active generation is claimed. No push/merge.

## Checkpoint — C1 panel declaration command preparation, 2026-10-24

Added backend role checks for resident and HA administrator, save-time
creation with staged guest-room defaults, planned-absence end validation,
and revision-checked ending of an active declaration. The functions prepare
immutable data only; persistence, command `operation_id` idempotency, end
audit and HA websocket ingress remain. Focused 9 and full V3 3,595 passed,
seed 3145, with two benign rewrite warnings. Three selected mutants killed;
Ruff lint/format, mypy 170 sources and diff check passed. Evidence:
`testing/C1_DECLARATION_COMMANDS.md`. Next: implement SQLite declaration
storage and atomic revision checks, then connect the command boundary.
Numeric Formula claim-context decision awaits Claude. Planning `0ca57a3`
remained read only. No active generation is claimed. No push/merge.

## Checkpoint — C1 SQLite household declaration audit, 2026-10-24

Added append-only SQLite declaration revisions with atomic create/end
compare-and-swap, exact `operation_id` retry results, restart rehydration and
active-at-time filtering. Ended and expired declarations stay in audit but
are absent from current reads. The writer host still needs to dispatch these
operations from authenticated Layer-8 commands; no active generation is
claimed. Focused storage tests 7 and full V3 3,602 passed, seed 3145, with
two benign rewrite warnings. Three selected mutants killed; Ruff lint/format,
mypy 171 sources and diff check passed. Evidence:
`testing/C1_DECLARATION_SQLITE.md`. Next: wire the durable command/result
boundary, then finish C1 generation composition and activation handoff.
Numeric Formula claim-context decision awaits Claude. Planning `0ca57a3`
remained read only. No push/merge.

## Checkpoint — C1 declaration writer handoff, 2026-10-24

Added matched writer-host dispatch/settlement for declaration SQL commands.
A mutating commit yields a result only after durable completion; exact replay
is a no-op with the first result. Failed work stays retained until explicit
retry or abandonment; a later command may recover the worker explicitly.
Focused writer tests 3 and full V3 3,605 passed, seed 3145, with two benign
rewrite warnings. Three selected mutants killed; Ruff lint/format, mypy 172
sources and diff check passed. Evidence: `testing/C1_DECLARATION_WRITER.md`.
Next: authenticated HA websocket ingress and cycle projection, plus the
remaining C1 composed generation activation. Numeric Formula claim-context
decision awaits Claude. Planning `0ca57a3` remained read only. No active
generation is claimed. No push/merge.

## Checkpoint — C1 composed registry candidate, 2026-10-24

Added `registry_candidate.py` for one pure Layer-2 staging pass across Room,
Zone, Topology, Person, declared context, Sensor, Fusion, Actuator and the
frozen Recovery handoff. Fusion staging can resolve the two core household
context claims as inputs; admin Sensor/Fusion definitions cannot own them.
Focused 27 and full V3 3,617 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed; Ruff lint, standalone-file format
check, mypy 173 sources
and diff check passed. Evidence: `testing/C1_REGISTRY_CANDIDATE.md`.
Next: compose semantic fingerprints, cross-layer inventory and activation
handoff without resolving the pending numeric Formula unit/claim gap.
Planning `0ca57a3` remained clean and read only. No active generation,
live HA test, push or merge is claimed.

## Checkpoint — C1 Person/Actuator semantic fingerprint maps, 2026-10-24

Staged Person inventory now exposes a frozen hash of each specified semantic
tuple, and staged Actuator inventory exposes the existing execution hash for
every Actuator, including zero-channel instances. Display-only Actuator
renames preserve the hash; role, user link and endpoint changes do not.
Focused 32 and full V3 3,619 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed; Ruff lint/format, mypy 173 sources
and diff check passed. Evidence: `testing/C1_PERSON_ACTUATOR_FINGERPRINTS.md`.
Next: Sensor/Fusion semantic fingerprint snapshots and candidate impact
classification; the numeric Formula claim/unit decision still awaits Claude.
Planning `0ca57a3` remained clean and read only. No active generation,
live HA test, push or merge is claimed.

## Checkpoint — C1 Fusion semantic fingerprint map, 2026-10-24

Fusion staging now freezes one resolved execution fingerprint per rule after
DAG/reference validation. Input order matters only for ordered strategies;
spatial coverage, weights, dwell and Formula version are included. This is
candidate metadata, not yet an impact record or installed FactSource.
Focused 31 and full V3 3,623 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed after strengthening the destination
coverage test; Ruff lint, mypy 173 sources and diff check passed. Format check
still reports baseline and touched-file layout differences in the modified
legacy Fusion files. Evidence: `testing/C1_FUSION_SEMANTIC_FINGERPRINT.md`.
Next: Sensor semantic fingerprint projection and candidate-vs-active impact
comparison. Numeric Formula claim/unit decision still awaits Claude.
Planning `0ca57a3` remained clean and read only. No active generation,
live HA test, push or merge is claimed.

## Checkpoint — C1 Sensor semantic fingerprint map, 2026-10-24

Sensor staging now freezes a resolved execution fingerprint per Sensor,
including HA read path, interpretation, unit-conversion version, availability
and source-shape gates, physical evidence policy and spatial coverage.
Presentation fields and Recovery observation role are excluded; the latter
has its own frozen generation handoff. Focused 44 and full V3 3,628 passed,
seed 3145, with two benign rewrite warnings. Three selected mutants killed;
Ruff lint/format, mypy 173 sources and diff check passed. Evidence:
`testing/C1_SENSOR_SEMANTIC_FINGERPRINT.md`. Next: compare candidate and
active semantic maps, compute the Layer-2 impact closure and prepare the
composed manifest. Numeric Formula claim/unit decision still awaits Claude.
Planning `0ca57a3` remained clean and read only. No active generation,
live HA test, push or merge is claimed.

## Checkpoint — C1 local Layer-2 impact delta, 2026-10-24

Added a pure comparison of staged registry candidates. Direct Sensor/Fusion
changes propagate through current-cycle Fusion edges, and the result names
retained addresses needing forced rewrite, old unclaimed addresses needing a
terminal unavailable fact, changed Actuators and the no-tracked presence
handoff. This is not the cross-layer impact/confirmation record or an active
cutover. Focused 13 and full V3 3,634 passed, seed 3145, with two benign
rewrite warnings. Four selected mutants killed; Ruff lint/format, mypy 174
sources and diff check passed. Evidence: `testing/C1_LAYER2_IMPACT_DELTA.md`.
Next: stage full definition fingerprints and composed cross-layer dependency
records, then durable manifest and cycle-boundary activation. Numeric Formula
claim/unit validation still awaits Claude. Planning `0ca57a3` remained clean
and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 pure Layer-2 cutover plan, 2026-10-24

Added a cutover plan from the local impact delta: exact previous-cycle
self-memory declarations and invalidations, Fusion reset/retain/cancel ids,
force-write and terminal addresses, and initial unavailable presence. No
owner is mutated. Focused 14 and full V3 3,635 passed, seed 3145, with two
benign rewrite warnings. Four selected mutants killed; Ruff lint/format,
mypy 174 sources and diff check passed. Evidence:
`testing/C1_LAYER2_CUTOVER_PLAN.md`. Next: apply the plan after a durable
composed commit at a cycle boundary, including retained Fusion deadline
rearming, while progressing definition/impact records. The numeric Formula
claim/unit validator decision still awaits Claude. Planning `0ca57a3`
remained clean and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 unaffected Fusion stability rebase, 2026-10-24

Added a pure rebase for pending Fusion dwell/grace across a generation
cutover. Due time, token and pending value survive; the deadline receives
the new generation id, so an old callback fails its fence. Mixed/stale
states reject. Focused 12 and full V3 3,639 passed, seed 3145, with two
benign rewrite warnings. Three selected mutants killed; Ruff lint/format,
mypy 174 sources and diff check passed. Evidence:
`testing/C1_FUSION_STABILITY_REBASE.md`. Next: rearm retained elapsed jobs
and apply the cutover plan after the durable composed commit. Numeric Formula
claim/unit validation still awaits Claude. Planning `0ca57a3` remained clean
and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 retained Fusion deadline rearm, 2026-10-24

Added a cutover adapter that replaces an old elapsed job with the rebased
Fusion deadline without extending its monotonic due time; overdue work is
scheduled for immediate recheck. Unrepresentable future deadlines cancel the
old job and clear pending state, retaining the token. Focused 26 and full V3
3,645 passed, seed 3145, with two benign rewrite warnings. Three selected
mutants killed; Ruff lint/format, mypy 174 sources and diff check passed.
Evidence: `testing/C1_FUSION_CUTOVER_REARM.md`. Next: wire this adapter and
the Layer-2 cutover plan into a durable composed-generation lifecycle owner.
Numeric Formula claim/unit validation still awaits Claude. Planning
`0ca57a3` remained clean and read only. No live HA test, push or merge.

## Checkpoint — C1 Fusion runtime cutover application, 2026-10-24

Added an adapter that applies the prepared Layer-2 reset/retain/cancel sets
to old Fusion timer/runtime state and returns an immutable new-owner state
map plus per-rule unrepresentable failures. It does not commit a manifest or
swap active owners. Focused 18 and full V3 3,649 passed, seed 3145, with two
benign rewrite warnings. Three selected mutants killed; Ruff lint/format,
mypy 175 sources and diff check passed. Evidence:
`testing/C1_FUSION_CUTOVER_APPLY.md`. Next: durable composed manifest,
cycle-boundary owner swap and activation of Layer-2 candidate. Numeric
Formula claim/unit validation still awaits Claude. Planning `0ca57a3`
remained clean and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 Layer-2 full definition fingerprint, 2026-10-24

Registry candidate staging now retains canonical JSON bytes and a SHA-256
of all declared fields plus resolved Person/Sensor/Fusion/Actuator execution
fingerprints. Display-only edits change the full fingerprint without a
semantic reset; HA presentation snapshots do not. This is candidate metadata,
not yet a reloadable layer-generation record. Focused 19 and full V3 3,654
passed, seed 3145, with two benign rewrite warnings. Three selected mutants
killed; Ruff lint/format, mypy 176 sources and diff check passed. Evidence:
`testing/C1_REGISTRY_DEFINITION_FINGERPRINT.md`. Next: stage a durable Layer-2
record/manifest from the canonical projection and cross-layer impact record,
then cut over owners between cycles. Numeric Formula claim/unit validation
still awaits Claude. Planning `0ca57a3` remained clean and read only. No live
HA test, push or merge is claimed.

## Checkpoint — C1 Layer-2 durable record staging, 2026-10-24

A validated registry candidate now stages one Layer-2 generation record using
its exact canonical definition bytes and verified SHA-256 fingerprint. The SQL
roundtrip stores and reads those bytes beside four test fixture layer records;
it does not demonstrate validated cross-layer composition or owner activation.
Focused 22 and full V3 3,657 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed; Ruff lint/format, mypy 176 sources
and diff check passed. Evidence: `testing/C1_LAYER2_DURABLE_RECORD.md`.
Next: implement reversible Layer-2 definition loading, then compose with real
Layer 3–6 records and activate between cycles. Numeric Formula claim/unit
validation still awaits Claude. Planning `0ca57a3` remained clean and read
only. No live HA test, push or merge is claimed.

## Checkpoint — C1 Layer-2 read digest, 2026-10-24

The history reader now recalculates SHA-256 for Layer-2 definition bytes
after canonical JSON and record/manifest checks. A regression test proved
that the old reader accepted changed canonical bytes; the new reader rejects
them. Startup fixtures now use a genuine Layer-2 digest. Focused 48 and full
V3 3,658 passed, seed 3145, with two benign rewrite warnings. Three targeted
mutants killed; Ruff lint/format, mypy 176 sources and diff check passed.
Evidence: `testing/C1_LAYER2_READ_DIGEST.md`. Next: decode stored Layer-2
definitions into validated candidate inputs for restart staging. Numeric
Formula claim/unit validation still awaits Claude. Planning `0ca57a3`
remained clean and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 Fusion cutover state installation, 2026-10-24

A newly constructed Fusion cycle owner now installs retained runtime state
from the prepared cutover result once before evaluation. It rejects unknown
rules, mismatched state/deadline generations, late/repeated installation and
a cycle from another generation. A rebased pending callback continues the DAG;
an old callback is inert. Focused 14 and full V3 3,663 passed, seed 3145,
with two benign rewrite warnings. Three selected mutants killed; Ruff
lint/format, mypy 176 sources and diff check passed. Evidence:
`testing/C1_FUSION_CUTOVER_INSTALL.md`. Next: connect this owner installation
to the durable composed-generation cycle boundary and decode stored Layer-2
definitions for restart. Numeric Formula claim/unit validation still awaits
Claude. Planning `0ca57a3` remained clean and read only. No live HA test,
push or merge is claimed.

## Checkpoint — C1 canonical composed impact record, 2026-10-24

A pure impact record now orders breaking/semantic-only consumer causes and
hashes the base composed id, five candidate layer fingerprints and entries.
Entry order does not change the fingerprint; changing a base, candidate or
cause does. Empty impact needs no confirmation. This does not yet classify
cross-layer consumers or authorize the commit. Focused 4 and full V3 3,667
passed, seed 3145, with two benign rewrite warnings. Three selected mutants
killed; Ruff lint/format, mypy 177 sources and diff check passed. Evidence:
`testing/C1_COMPOSED_IMPACT_RECORD.md`. Next: connect owning-layer impact
classifiers, verify the reviewed fingerprint at commit, and install the
validated composed owners between cycles. Numeric Formula claim/unit
validation still awaits Claude. Planning `0ca57a3` remained clean and read
only. No live HA test, push or merge is claimed.

## Checkpoint — C1 impact confirmation guard, 2026-10-24

A pure guard now verifies that the staged preview is canonical, its base is
still the active composed generation and any impact entries carry the exact
reviewed fingerprint. Empty impact needs no confirmation; a supplied stale
digest still rejects. Focused 6 and full V3 3,669 passed, seed 3145, with two
benign rewrite warnings. Four selected mutants killed; Ruff lint/format,
mypy 177 sources and diff check passed. Evidence:
`testing/C1_IMPACT_CONFIRMATION_GUARD.md`. Next: connect this guard to the
authenticated durable command, owning-layer classifiers and cycle-boundary
activation. Numeric Formula claim/unit validation still awaits Claude.
Planning `0ca57a3` remained clean and read only. No live HA test, push or
merge is claimed.

## Checkpoint — C1 confirmed composed SQL write, 2026-10-24

A confirmed SQL command now binds manifest base/layers/fingerprint to its
impact preview and checks the current committed base plus reviewed digest
inside the same SQLite transaction as the composed manifest. Identical
retries remain no-ops; rejected commands leave both tables untouched.
Focused 6 and full V3 3,675 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed; Ruff lint/format, mypy 177 sources
and diff check passed. Evidence: `testing/C1_CONFIRMED_COMPOSED_SQL.md`.
Next: supply real validated Layer 3–6 records and cross-layer impact entries,
wire authenticated command settlement, and swap owners between cycles.
Numeric Formula claim/unit validation still awaits Claude. Planning
`0ca57a3` remained clean and read only. No live HA test, push or merge is
claimed.

## Checkpoint — C1 Layer-2 archive envelope, 2026-10-24

A strict Layer-2 archive reader now checks record layer, canonical bytes,
SHA-256, exact declaration wrapper/fields and resolved execution maps. It
returns detached canonical sections for subsequent typed restaging; it does
not yet rebuild a candidate. Tests cover an empty definition and one real
staged Sensor, plus malformed shapes with recomputed valid digests. Focused
10 and full V3 3,685 passed, seed 3145, with two benign rewrite warnings.
Three selected mutants killed; Ruff lint/format, mypy 178 sources and diff
check passed. Evidence: `testing/C1_LAYER2_ARCHIVE_ENVELOPE.md`. Next:
reconstruct typed declarations against the installed core conversion and
formula registries, then restage with fresh HA snapshots. The numeric
Formula claim/unit validator contract still awaits Claude. Planning
`0ca57a3` remained clean and read only. No live HA test, push or merge is
claimed.

## Checkpoint — C1 composed writer handoff, 2026-10-24

A reviewed composed SQL command now uses the shared writer host with
matched attempt settlement before exposing its result. First commit reports
mutation; exact retries are no-ops. A failed command stays retained until
explicit retry or abandonment, and another command cannot displace it.
Focused 3 and full V3 3,688 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed; Ruff lint/format, mypy 179 sources
and diff check passed. Evidence: `testing/C1_COMPOSED_WRITER_HANDOFF.md`.
Next: connect authenticated Layer-8 command ingress, validated cross-layer
records and cycle-boundary owner activation. Numeric Formula claim/unit
validation still awaits Claude. Planning `0ca57a3` remained clean and read
only. No live HA test, push or merge is claimed.

## Checkpoint — C1 spatial archive decode, 2026-10-24

The Layer-2 archive now reconstructs typed Room, Zone, ZoneRoleBinding and
Opening declarations with exact tagged types, fields and canonical Zone
membership. Restaging uses a fresh HA area snapshot and rejects an area
removed since commit. Focused 8 and full V3 3,696 passed, seed 3145, with
two benign rewrite warnings. Three selected mutants killed; Ruff lint/format,
mypy 180 sources and diff check passed. Evidence:
`testing/C1_SPATIAL_ARCHIVE_DECODE.md`. Next: decode the remaining Layer-2
declarations, restage a complete candidate with current core registries and
HA snapshots, then connect it to composed activation. Numeric Formula
claim/unit validation still awaits Claude. Planning `0ca57a3` remained clean
and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 Person/context archive decode, 2026-10-24

The Layer-2 archive now reconstructs typed Person, declared-context calendar
sources and guest defaults. Tests restage against fresh HA inventories and
reject removed Person and calendar IDs. Focused 7 and full V3 3,703 passed,
seed 3145, with two benign rewrite warnings. Three selected mutants killed;
Ruff lint/format, mypy 181 sources and diff check passed. Evidence:
`testing/C1_CONTEXT_ARCHIVE_DECODE.md`. Next: decode Sensor, Fusion and
Actuator declarations, then restage the whole registry candidate and bind
its resolved execution fingerprints to the archived record. Numeric Formula
claim/unit validation still awaits Claude. Planning `0ca57a3` remained clean
and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 Actuator archive decode, 2026-10-24

The Layer-2 archive now reconstructs typed Actuators, channels, Location and
hold duration. Restaging against current HA entities and core bindings
reproduces the CA4-151 observation-set membership for `never`, `reconcile`
and `require_confirmation`; missing current references reject. Focused 9 and
full V3 3,712 passed, seed 3145, with two benign rewrite warnings. Three
selected mutants killed; Ruff lint/format, mypy 182 sources and diff check
passed. Evidence: `testing/C1_ACTUATOR_ARCHIVE_DECODE.md`. Next: decode
Sensor and Fusion declarations, restage the whole RegistryCandidate and
compare its resolved fingerprints with the archived record. Numeric Formula
claim/unit validation still awaits Claude. Planning `0ca57a3` remained clean
and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 Mapping Sensor archive decode, 2026-10-24

Archived MappingInterpretation Sensors now decode to typed definitions,
including read binding, Location, source-age gate, default distinction and
`recovery_observation`. Fresh Sensor staging reproduces semantic fingerprints
and CA4-151 observation membership; unknown archive shapes reject. Focused
13 and full V3 3,725 passed, seed 3145, with two benign rewrite warnings.
Three selected mutants killed; Ruff lint/focused format, mypy 183 sources and
diff check passed. Repository-wide formatter reports two pre-existing Fusion
files; see `testing/C1_MAPPING_SENSOR_ARCHIVE_DECODE.md`. Next: decode other
Sensor interpretations and Fusion declarations, then restage the complete
RegistryCandidate and compare resolved fingerprints with archived records.
Numeric Formula claim/unit validation still awaits Claude. Planning `0ca57a3`
remained clean and read only. No live HA test, push or merge is claimed.

## Checkpoint — C1 non-Formula Fusion archive decode, 2026-10-24

Archived Direct, Precedence, Unanimity and Weighted Quorum Fusion rules now
decode to typed declarations, including FactRefs, weights and Stability.
Fresh DAG staging reproduces semantic fingerprints/order and rejects missing
producers. Focused 10 and full V3 3,735 passed, seed 3145, with two benign
rewrite warnings. Three selected mutants killed; Ruff lint/focused format,
mypy 184 sources and diff check passed. Repository-wide format still reports
the same two pre-existing Fusion files. Evidence:
`testing/C1_NONFORMULA_FUSION_ARCHIVE_DECODE.md`. Next: decode remaining
Sensor interpretations, then compose a complete restart candidate and compare
its resolved fingerprints against the stored archive. FormulaStrategy claim/
unit validation awaits Claude. Planning `0ca57a3` remained clean/read only.
No live HA test, push or merge is claimed.

## Checkpoint — C1 supported Layer-2 archive restage, 2026-10-24

The typed spatial, context, Mapping Sensor, non-Formula Fusion and Actuator
decoders now feed one fresh RegistryCandidate staging pass. Its canonical
bytes and fingerprint must match the archived definition and resolved
execution; changed HA entity/core channel bindings reject. Focused 6 and
full V3 3,741 passed, seed 3145, with two benign rewrite warnings. Three
selected mutants killed; Ruff lint/focused format, mypy 185 sources and diff
check passed. Repository-wide formatter still reports the same two previously
committed Fusion files. Evidence:
`testing/C1_SUPPORTED_LAYER2_ARCHIVE_RESTAGE.md`. Next: expand Sensor and
Formula decoders, then connect the validated Layer-2 restart candidate to
composed-generation activation. Formula claim/unit validation awaits Claude.
Planning `0ca57a3` remained clean/read only. No live HA test, push or merge.

## Checkpoint — CA4-153 FactValueContract, 2026-10-24

Planning advanced to `668c43d` (read only). CA4-153 resolves the prior
Formula claim/unit validator decision with a Layer-1 FactValueContract and
ordered input contracts at Formula binding. The reconciliation table above
records its C1 and dependent-layer responsibilities. Implemented only the
frozen three-kind contract and its shape validation in this block. Focused
11 and full V3 3,752 passed, seed 3145, with two benign rewrite warnings;
three selected mutants killed. Ruff lint/focused format, mypy 186 sources and
diff check passed. Evidence: `testing/C1_FACT_VALUE_CONTRACT.md`. The
MappingInterpretation non-string/non-boolean value ambiguity was sent to the
developer; keep existing behavior until clarified. Next: derive unambiguous
Sensor/core contracts, refactor Fusion staging to topological contract
resolution, and pass ordered contracts to Formula validators. No live HA
test, push, merge or planning edit.

## Checkpoint — CA4-153 numeric Formula validator boundary, 2026-10-24

Added a frozen `ResolvedFormulaPlan` and pure four-argument validators for
`numeric.difference.v1` and `numeric.hysteresis_condition.v1`. They check
ordered numeric input units, hysteresis boolean self-memory, destinations,
strict thresholds and closed configuration fields. Focused 18 and full V3
3,770 passed, seed 3145, with two benign rewrite warnings. Three selected
mutants killed; Ruff lint/focused format, mypy 187 sources and diff check
passed. Evidence: `testing/C1_NUMERIC_FORMULA_CONTRACTS.md`. This is the
validator boundary only: RegisteredFormula and Fusion DAG staging still use
their old three-argument interface. Next: derive claim contracts in DAG
order and pass them to the validators; then register/evaluate both numeric
formulas. The MappingInterpretation non-string/non-boolean ambiguity remains
with the developer. Planning `668c43d` stayed read only. No live HA test,
push or merge.

## Checkpoint — CA4-154 Mapping output restriction, 2026-10-25

Planning advanced to `1aba40d` (clean/read only). Mapping staging and archived
Mapping Sensor decoding now reject null, numeric, object, mixed and empty
output domains and duplicate/empty categorical values. `SensorCandidate`
exposes immutable value contracts by state claim for Mapping, Numeric, Bucket,
Calendar and core Person inputs. The CA4-153 Mapping ambiguity is resolved.
Focused 85 and full V3 3,776 passed, seed 3145, with two benign rewrite
warnings. Three selected mutants killed; Ruff lint/focused format, mypy 188
sources and diff check passed. Evidence:
`testing/C1_MAPPING_OUTPUT_CONTRACT.md`. Next: derive Fusion contracts in
topological order, pass ordered contracts to RegisteredFormula validators,
then bind the numeric Formula registrations. No live HA test, push, merge or
planning edit.

## Checkpoint — C1 numeric Formula pure execution, 2026-10-25

Pure compute functions for `numeric.difference.v1` and
`numeric.hysteresis_condition.v1` now implement finite numeric input,
unavailable handling, exact entry/exit boundaries, boolean self-memory only
inside the band and lower-confidence selection. Focused binding/execution 33
and full V3 3,791 passed, seed 3145, with two benign rewrite warnings. Three
selected mutants killed; Ruff lint/focused format, mypy 188 sources and diff
check passed. Evidence: `testing/C1_NUMERIC_FORMULA_EXECUTION.md`. The
developer was asked to resolve (1) FactValueContract for structured
`household.guest_stay`/`household.planned_absence` values and (2) the
self-memory output-contract dependency in Formula validation. Continue
independent C1 work while those answers are pending. Planning `1aba40d`
remained clean/read only. No live HA test, push or merge.

## Checkpoint — C1 non-Formula value contract resolver, 2026-10-25

A pure resolver now enforces Direct inheritance, Precedence contract equality
and boolean input contracts for Unanimity/Weighted Quorum. Formula remains a
separate validator path. Focused 13 and full V3 3,804 passed, seed 3145,
with two benign rewrite warnings. Three selected mutants killed; Ruff
lint/focused format, mypy 189 sources and diff check passed. Evidence:
`testing/C1_NONFORMULA_VALUE_CONTRACT.md`. This helper is not yet wired into
the Fusion DAG. The two specification clarifications on structured core
claim contracts and Formula self-memory resolution are still pending.
Planning `1aba40d` remained clean/read only. No live HA test, push or merge.

## Checkpoint — C1 non-Formula DAG value contracts, 2026-10-25

The pure contract pass now propagates Sensor and explicitly supplied core
contracts through a validated non-Formula evaluation order, rejecting missing
inputs, bad order, output collisions, previous-cycle inputs and mixed
Precedence contracts. Focused 17 and full V3 3,808 passed, seed 3145, with
two benign rewrite warnings. Three selected mutants killed; one Formula-only
guard mutant was equivalent because the strategy resolver also rejects it.
Ruff lint/focused format, mypy 189 sources and diff check passed. Evidence:
`testing/C1_NONFORMULA_DAG_CONTRACTS.md`. It still needs wiring into the
candidate owner after the core structured-claim and Formula self-memory
contract clarifications. Planning `1aba40d` stayed clean/read only. No live
HA test, push or merge.

## Checkpoint — C1 quantitative Sensor archive decode, 2026-10-25

Added a typed restart decoder for Numeric and Bucket Sensors. It reconstructs
unit contracts from the current core registry, verifies exact HA state-unit
metadata from a fresh snapshot, preserves declared attribute units, and
rejects changed conversion versions or invalid archived shapes. Focused 13
and full V3 3,821 passed, seed 3145; three selected mutants killed. Ruff
lint/focused format, mypy 190 sources and diff check passed. Evidence:
`testing/C1_QUANTITATIVE_SENSOR_ARCHIVE_DECODE.md`. This decoder is not yet
wired into the combined archive restager; mixed Sensor inventory and fresh
source-unit snapshot plumbing remain. The structured core-claim and Formula
self-memory clarifications are still pending. Planning `1aba40d` stayed
clean/read only. No live HA test, push or merge.

## Checkpoint — C1 mixed Sensor archive restage, 2026-10-25

The supported Layer-2 restart path now dispatches Mapping, Numeric and Bucket
Sensors in archive order, then compares a fresh candidate's canonical bytes
and fingerprints with storage. Quantitative members require an explicit current
core unit registry and fresh HA unit snapshot. Focused restage 7 and full V3
3,822 passed, seed 3145; three selected mutants killed after strengthening a
snapshot-presence test. Ruff lint/focused format, mypy 191 sources and diff
check passed. Evidence: `testing/C1_MIXED_SENSOR_ARCHIVE_RESTAGE.md`. Formula
archive decoding, unsupported Sensor variants and the HA adapter that supplies
the fresh unit snapshot remain; the structured core-claim and Formula
self-memory clarifications are still pending. Planning `1aba40d` stayed
clean/read only. No live HA test, push or merge.

## Checkpoint — C1 Calendar Sensor archive decode, 2026-10-25

The supported restart path now decodes Calendar Sensors through the existing
keyword-classifier and input staging rules, preserves priority and value
contracts, and rejects archived units or incomplete vocabulary. The shared
read decoder accepts CalendarWindowReadBinding while still validating source
tags. Focused 34 and full V3 3,823 passed, seed 3145; three selected mutants
killed. Ruff lint/focused format, mypy 192 sources and diff check passed.
Evidence: `testing/C1_CALENDAR_SENSOR_ARCHIVE_DECODE.md`. PersonState is a
core-only interpretation; Formula archive decoding and the HA adapter for
fresh quantitative source-unit snapshots remain. The structured core-claim
and Formula self-memory clarifications are still pending. Planning `1aba40d`
stayed clean/read only. No live HA test, push or merge.

## Checkpoint — C1 candidate Sensor unit snapshot, 2026-10-25

`RegistryHASnapshot` now carries HA Sensor state units, and complete candidate
staging rechecks every quantitative state Sensor's declared source unit against
that snapshot. The supported restart path uses the same map for quantitative
decoding; attribute-unit authority does not use HA state metadata. Focused 42
and full V3 3,825 passed, seed 3145; three selected mutants killed. Ruff
lint/focused format, mypy 192 sources and diff check passed. Evidence:
`testing/C1_CANDIDATE_SENSOR_UNIT_SNAPSHOT.md`. The HA bootstrap adapter must
still collect current unit metadata. Formula claim/unit integration awaits the
structured core-claim and self-memory clarifications; planning `1aba40d`
stayed clean/read only. No live HA test, push or merge.

## Checkpoint — C1 HA Sensor unit snapshot adapter, 2026-10-25

Added a narrow HA adapter that reads current `unit_of_measurement` once per
distinct quantitative state Sensor entity and returns an immutable primitive
map for `RegistryHASnapshot`. Attribute-authority and nonquantitative Sensors
cause no lookup; missing/non-string units remain absent for candidate rejection.
Focused 8 and full V3 3,833 passed, seed 3145; three selected mutants killed.
Ruff lint/focused format, mypy 193 sources and diff check passed. Evidence:
`testing/C1_HA_SENSOR_UNIT_SNAPSHOT.md`. A composition/bootstrap caller must
still invoke the adapter. Formula staging still awaits the structured core
claim and self-memory spec clarifications; planning `1aba40d` stayed clean/read
only. No live HA test, push or merge.

## Open specification clarification — empty Calendar classifier, 2026-10-25

Layer 2 §4 and the existing runtime test permit `KeywordClassifier({}, [])` as
an explicit always-unavailable Calendar interpretation. CA4-153 Layer 1 §3
requires every categorical `FactValueContract` to have a nonempty vocabulary;
`derive_sensor_value_contract` therefore rejects that otherwise valid Calendar
Sensor during candidate staging. Asked the developer whether planning should
reject the empty Calendar configuration or define an explicit contract for an
always-unavailable output. Do not change either rule until resolved. The prior
structured core-claim and Formula self-memory clarifications also remain open.

## Checkpoint — CA4-154–157 planning reconciliation and staging, 2026-10-25

Planning advanced to `aa8ed5b` and remained clean/read only. The reconciliation
table above now includes CA4-154–157. CA4-154 Mapping behavior already matches
the reaffirmed contract. Implemented CA4-155's `structured(schema_id)`, core
household schema contracts, closed household value constructors and rejection
of structured Fusion inputs. CA4-157 rejects empty Calendar classifiers at
staging and archive restage. Added pure CA4-156 numeric output declarers;
active Formula registry/DAG wiring remains next. Regressions were observed
failing before each change. Focused 110 and full V3 3,853 passed, seed 3145;
four selected mutants killed. Ruff lint, mypy 193 sources, focused format
(excluding the two pre-existing Fusion format-drift files) and
diff check passed. Evidence: `testing/C1_CA4155_CA4157_STAGING.md`. The three
previously open specification questions are resolved by `aa8ed5b`; runtime
integration, impact classification and consumer diagnostics remain. No live
HA test, push or merge.

## Checkpoint — CA4-156 Formula DAG and archive restage, 2026-10-25

Planning remains at `aa8ed5b`, clean and read only. `RegisteredFormula` now
requires an output declarer and a four-argument validator returning
`ResolvedFormulaPlan`. Complete candidate staging derives Sensor, core context
and Fusion contracts in DAG order; it compiles, declares and validates each
Formula with `None` only in self-memory positions during declaration. Numeric
difference/hysteresis registrations enforce configured units and boolean
self-memory; output changes, structured values and runtime values outside the
declared contract reject. The typed archive decoder now restages Formula
rules with their core registry, verifies duplicate-key rejection and requires
exact stored semantics. CA4-153–156 reconciliation rows above reflect this
slice; CA4-157 staging remains in the preceding committed block.

Regression failures were observed before the registry and archive migration.
Focused numeric Formula tests: 5 passed. Full V3 suite: 3,862 passed with seed
3145 and two benign pytest rewrite warnings. Three selected source mutants
were killed and restored. Ruff lint, focused format check (excluding two
pre-existing Fusion format-drift files), mypy 193 sources and diff check
passed. Evidence: `testing/C1_CA4156_FORMULA_DAG_ARCHIVE.md`. Next C1 work:
compose Layer-0 value-contract impact and exact consumer binding, including
structured schema-version changes and Calendar upgrade diagnostics. No live
HA test, planning edit, push or merge.

## Checkpoint — C1 exact fact-consumer impact, 2026-10-25

Planning `aa8ed5b` remained clean/read only. Added an exact declared binding
classifier in `runtime/fact_consumer_impact.py` and focused tests. It emits
`breaking` for missing producers or changed FactValueContracts (including
structured schema versions), `semantic_only` for execution fingerprint changes,
and no entry for an exact match; inconsistent active bindings reject. A failing
preimplementation regression was observed. Focused 14 and full V3 3,876 passed
with Hypothesis seed 3145; three selected mutants killed. Ruff lint/focused
format, mypy 194 sources and diff check passed. Evidence:
`testing/C1_FACT_CONSUMER_IMPACT.md`. Next: extract exact Layer-3–7 consumer
bindings, aggregate their causes and compose the complete impact preview;
Calendar archive upgrade diagnostics remain separate bootstrap work. No live
HA test, planning edit, push or merge.

## Checkpoint — C1 producer signatures and consumer aggregation, 2026-10-25

Planning `aa8ed5b` remained clean/read only. Added
`runtime/registry_producer_signatures.py` for immutable exact Sensor/Fusion
claim contracts and own execution fingerprints, plus
`runtime/fact_consumer_inventory.py` for deterministic per-consumer aggregation
of already validated bindings. The latter gives `breaking` priority and retains
sorted distinct causes. Preimplementation regressions failed; focused 3 and 8,
combined full V3 3,887 passed with Hypothesis seed 3145. Six selected mutants
were killed; Ruff lint/focused format, mypy 196 sources and diff check passed.
Evidence: `testing/C1_REGISTRY_PRODUCER_SIGNATURES.md` and
`testing/C1_FACT_CONSUMER_INVENTORY.md`. The research inventory in
`testing/C1_CONSUMER_BINDING_READINESS.md` confirms Layer-3–7 validated binding
exports do not exist yet. Sensor/Fusion own fingerprints alone do not carry
transitive Fusion impact; next add the Layer-2 effective semantic delta to
consumer classification before composing any preview. Calendar code-upgrade
invalidation still needs composed bootstrap staging and diagnostic ownership.
No live HA test, planning edit, push or merge.

## Checkpoint — C1 transitive Fusion consumer impact, 2026-10-25

Planning `aa8ed5b` remained clean/read only. Added
`runtime/layer2_impacted_sources.py` to expose affected Fusion output claims
from the existing Layer-2 dependency delta. The exact consumer classifier and
aggregator now accept explicit upstream semantic impact; they preserve actual
producer fingerprints and let a missing source or changed value contract win
as `breaking`. Preimplementation regression failed; focused 33 and full V3
3,898 passed with Hypothesis seed 3145. Three selected mutants killed; Ruff
lint/focused format, mypy 198 sources and diff check passed. Evidence:
`testing/C1_LAYER2_TRANSITIVE_FACT_IMPACT.md`. The core household signature
gap is recorded in `testing/C1_CORE_HOUSEHOLD_SIGNATURE_RESEARCH.md`; a
developer decision on explicit versions/projections was requested. Next C1
work: integrate the validated consumer inventories as their owning Layer-3–7
stagers become available; Calendar bootstrap invalidation needs the composed
restaging owner. No live HA test, planning edit, push or merge.

## Checkpoint — C1 Layer-3 state FactSlot prerequisite, 2026-10-25

Planning `aa8ed5b` stayed clean/read only. Added `runtime/learning_fact_slot.py`
with a typed `FactSlot` and pure state-source resolution requiring both a
state-kind type claim and an exact `(fact_type, Location, owner)` static claim.
An event type claim alone cannot prove an exact event source Location and is
rejected here. This is not full SampleBinding admission or a validated Layer-3
consumer export. A preimplementation regression failed; focused 9 and full V3
3,907 passed with Hypothesis seed 3145. Three selected mutants killed; Ruff
lint/focused format, mypy 198 sources and diff check passed. Evidence:
`testing/C1_LEARNING_FACT_SLOT.md`. Next: establish owner-validated exact event
source inventory and the registered learning-type/retention staging boundary
before Layer-3 consumer export. Core household semantic-version decision remains
pending. No live HA test, planning edit, push or merge.

## Checkpoint — Layer-3 AsOfStateFeature prerequisite, 2026-10-25

Planning advanced to `ed46e7a` (clean/read only); the CA4-158 reconciliation
row above records the new core-producer rule, with its implementation still in
progress. Added `runtime/learning_asof_feature_staging.py` for exact state
source, name and required/optional missing-representation checks. Hardened
`ResolvedFactSlot` and `StagedAsOfStateFeature` so callers cannot construct
validated results directly. Regressions failed before implementation/fixes.
Focused Layer-3 tests 24 passed; combined V3 3,922 passed with Hypothesis seed
3145, excluding the concurrently developed CA4-158 test module. Four selected
AsOf and one resolved-slot constructor mutants killed; Ruff lint/focused
format, mypy 200 sources and diff check passed. Evidence:
`testing/C1_LAYER3_ASOF_FEATURE_STAGING.md`,
`testing/C1_LEARNING_FACT_SLOT.md`, and the exact event-source gap in
`testing/C1_LAYER3_EVENT_SOURCE_GAP.md`. This is not SampleBinding admission.
Next: CA4-158 core signature registry/archive/impact integration and the
remaining Layer-3 anchor/outcome/family/retention staging. No live HA test,
planning edit, push or merge.

## Checkpoint — CA4-158 core producer signatures and impact, 2026-10-25

Planning `ed46e7a` stayed clean/read only. Core household staging now emits
versioned RFC-8785/SHA-256 signatures for guest stay and planned absence, plus
untracked household presence when no resident is tracked. Candidate staging
indexes exact claims and compares these producers in the Layer-2 delta. The
canonical definition archives `resolved_execution.core_producers`; strict
restage rejects missing or altered core fingerprints. Guest keyword and room
default changes classify as semantic-only for exact consumers, and the first
tracked resident replaces the static presence producer with generated Fusion.
The old four-map archive envelope is deliberately rejected; composed bootstrap
code-upgrade invalidation remains open. Regressions failed before each slice;
focused tests and 3,944 full V3 tests passed with Hypothesis seed 3145. Selected
mutations for pure signatures, archive projection and candidate/impact/signature
integration were killed. See `testing/C1_CA4158_CORE_PRODUCER_SIGNATURES.md`,
`testing/C1_CA4158_CORE_EXECUTION_ARCHIVE.md`, and
`testing/C1_CA4158_CORE_IMPACT_INTEGRATION.md`. No live HA test, planning edit,
push or merge. Next: composed Layer-0 bootstrap classification and remaining
Layer-3 anchor/outcome/family/retention staging; exact event-source inventory
still needs an owning contract.

## Checkpoint — Layer-3 JSON and PointOutcome prerequisites, 2026-10-26

Planning `ed46e7a8` stayed clean/read only. `learning_canonical_json_object.py`
now freezes bounded RFC-8785 object parameters: exact safe integers, finite
floats without negative zero, valid Unicode, depth at most eight and encoded
size at most 16 KiB. The parser must reject duplicate names before this
object validator. `learning_point_outcome_staging.py` now stages a `PointOutcome`
against an exact typed state claim, with `None` or positive `Window` horizon;
the cross-anchor horizon rule remains for SampleBinding admission. The JSON
regression failed before implementation; 21 JSON and 15 PointOutcome focused
tests passed. Three selected mutants per module were killed. Full V3: 3,980
passed with Hypothesis seed 3145; Ruff lint, changed-file format, mypy 202
sources and diff check passed. Evidence:
`testing/C1_LAYER3_CANONICAL_JSON_OBJECT.md` and
`testing/C1_LAYER3_POINT_OUTCOME_STAGING.md`. A read-only bootstrap audit
found CA4-158 code-upgrade handling needs a composed restage/consumer/
system-actor owner; see `testing/C1_CA4158_BOOTSTRAP_GAP.md`. No live HA test,
planning edit, push or merge. Next: Layer-3 anchor, aggregate/sequence and
SampleBinding staging; the exact event-source inventory still needs its
owning contract.

## Checkpoint — Layer-3 interval anchor prerequisite, 2026-10-26

Planning `ed46e7a8` stayed clean/read only. `IntervalAnchor` now stages only
a concrete, revalidated positive `Window` of at least 300 seconds. Its
result cannot be constructed directly and does not schedule an engine-cycle
timer or admit a full SampleBinding. The regression failed at collection
before implementation; ten focused and 3,990 full V3 tests passed with
Hypothesis seed 3145. Three selected mutants were killed; Ruff lint,
changed-file format, mypy 203 sources and diff check passed. Evidence:
`testing/C1_LAYER3_INTERVAL_ANCHOR_STAGING.md`. No live HA test, planning
edit, push or merge. Next: state transition anchor and remaining binding
semantics; exact event-source ownership needs a planning decision.

## Checkpoint — Layer-3 future state fraction outcome, 2026-10-26

Planning `ed46e7a8` stayed clean/read only. A future state fraction outcome
now requires an exact state claim, staged boolean/categorical value contract,
positive revalidated horizon and nonempty unique qualifying values from the
closed vocabulary. It emits canonical boolean/category order and seals its
staged result. Historical fraction reconstruction and coverage remain later
SampleBinding work. The regression failed at collection before implementation;
twelve focused and 4,002 full V3 tests passed with Hypothesis seed 3145. Three
selected mutants were killed; Ruff lint, changed-file format, mypy 204 sources
and diff check passed. Evidence:
`testing/C1_LAYER3_FUTURE_FRACTION_OUTCOME_STAGING.md`. No live HA test,
planning edit, push or merge. Next: state transition anchor and the common
SampleBinding/retention owner; exact event-source ownership remains pending.

## Checkpoint — Layer-3 household-context classification, 2026-10-26

Planning `ed46e7a8` stayed clean/read only. A pure CA4-123 classifier now
derives behavior versus physical learning from the exact core-owned
person-related fact-type list used by features, outcomes and episode members.
An anchor-only slot never changes the class. This does not yet censor samples
or abstain live egress. The regression failed at collection before
implementation; twenty focused and 4,022 full V3 tests passed with Hypothesis
seed 3145. Three selected mutants were killed; Ruff lint, changed-file
format, mypy 205 sources and diff check passed. Evidence:
`testing/C1_LAYER3_HOUSEHOLD_CONTEXT_CLASSIFICATION.md`. No live HA test,
planning edit, push or merge. Next: wire this rule to a validated learner
instance and implement the history-context censoring owner. Exact event-source
ownership is pending a planning decision.

## Checkpoint — Layer-3 state transition anchor prerequisite, 2026-10-26

Planning `ed46e7a8` stayed clean/read only. A state transition anchor now
resolves an exact state claim and copies optional from/to EvidenceValue filter
tuples into immutable payloads. This stages a source and declared data only;
filter matching, source-contract compatibility, history coverage and complete
SampleBinding admission remain separate. The regression failed at collection
before implementation; eleven focused and 4,033 full V3 tests passed with
Hypothesis seed 3145. Three selected mutants were killed; Ruff lint,
changed-file format, mypy 206 sources and diff check passed. Evidence:
`testing/C1_LAYER3_STATE_TRANSITION_ANCHOR_STAGING.md`. No live HA test,
planning edit, push or merge. Next: the common binding/retention owner and
source-contract filter validation; event-source ownership awaits planning.

## Checkpoint — CA4-159 exact event inventory and Layer-3 staging, 2026-10-26

Planning advanced to clean/read-only `b74eb49b`; the CA4-159 reconciliation
row above records the approved Layer-0 owner and current implementation.
`EventProducerDeclaration` now composes against exact registered Locations,
event-kind type claims and owner ids into an immutable O(1) index. The Layer-2
candidate derives manual-control and manual-hold event keys from staged
Actuator channel rooms, deduplicated by room. Layer-3 exact event FactSlot,
EventOccurrenceAnchor and EventWindowOutcome staging reject a type-level event
claim without its exact declaration. Pure event consumer impact marks exact
producer removal or owner replacement `breaking`. Regression tests failed
before the new modules and before candidate recomposition. Focused event tests
passed; full V3 4,093 passed with Hypothesis seed 3145. Six selected
composition/integration/impact mutants and four selected Layer-3 mutants were
killed. Ruff lint, changed-file format, mypy 210 sources and diff check passed.
Evidence: `testing/C1_CA4159_EVENT_INVENTORY_INTEGRATION.md` and
`testing/C1_CA4159_LAYER3_EVENT_STAGING.md`. No live HA test, planning edit,
push or merge. Next: complete event declarations from Layer 4/5/6/7 owners,
compose their consumer bindings, and enforce the exact claim at an actual
runtime event append port with a Layer-0 §10 producer diagnostic. Existing
`LossFreeCycleOwner` receives already authorized events and is not that port.

## Checkpoint — Layer-3 time-to-event outcome staging, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A `TimeToEventOutcome` now
requires a CA4-159 exact event producer, revalidated positive `Window` and
optional detached EvidenceValue filters. The result constructor is sealed.
This is declaration staging only; first-event selection and right-censoring
at the first incomplete observation remain with the historical sample
builder. The regression failed at collection before implementation; twelve
focused and 4,105 full V3 tests passed with Hypothesis seed 3145. Three
selected mutants were killed; Ruff lint, changed-file format, mypy 211
sources and diff check passed. Evidence:
`testing/C1_LAYER3_TIME_TO_EVENT_OUTCOME_STAGING.md`. No live HA test,
planning edit, push or merge. Next: common SampleBinding admission with
anchor/outcome cross-rules, registered learning type constraints and
history/retention requirements; CA4-159 runtime event authorization and
remaining producing layers remain open.

## Checkpoint — Layer-3 causal aggregate and sequence feature staging, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `CausalAggregateFeature` now
resolves exact event/state sources and permits `event_count` only on events,
`true_duration` only on boolean states, and `mean`/`minimum`/`maximum` only
on numeric states with staged value contracts. `CausalSequenceFeature`
resolves exact event or state sources, revalidates its positive window, and
requires `max_items` within a positive caller-supplied resource budget; the
spec supplies no global numeric ceiling. Both feature kinds validate names,
requiredness, registered missing representations and duplicate names within
their declaration tuple. These are declaration prerequisites only; complete
`SampleBinding` admission must enforce uniqueness across feature kinds,
family rules, retention/current-buffer availability and historical coverage.
The regression tests failed at collection before implementation. Focused
aggregate/sequence tests passed 36; full V3 4,141 passed with Hypothesis seed
3145. Two selected aggregate and three selected sequence mutants were killed;
Ruff lint, changed-file format, mypy 214 sources and diff check passed.
Evidence: `testing/C1_LAYER3_CAUSAL_AGGREGATE_FEATURE_STAGING.md` and
`testing/C1_LAYER3_CAUSAL_SEQUENCE_FEATURE_STAGING.md`. No live HA test,
planning edit, push or merge. Next: a common binding stager that joins the
feature kinds and checks anchor/outcome cross-rules, followed by the
Layer-0 history/retention admission owner. CA4-159 runtime event append
authorization and remaining producer declarations are still open.

## Checkpoint — Layer-3 SampleBinding structural assembly, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A sealed SampleBinding shape
now joins already staged anchors, feature declarations and outcomes, rejects
duplicate names across the three feature kinds, and requires a positive
`PointOutcome.horizon` when the anchor is a state transition or event
occurrence. Binding id/version and usage have primitive bounded shape checks.
`NoOutcome` remains structurally representable but awaits the registered
learning-family validator; this is not full binding admission. Retention,
current-buffer feasibility, filter/value-family rules and historical sample
construction remain separate. The regression failed at collection before
implementation; fifteen focused and 4,172 full V3 tests passed with seed
3145. Two selected mutants were killed; Ruff lint, changed-file format, mypy
216 sources and diff check passed. Evidence:
`testing/C1_LAYER3_SAMPLE_BINDING_SHAPE.md`. No live HA test, planning edit,
push or merge. Next: bind the shape to registered learning types and
Layer-0 history/retention requirements, then construct samples from complete
observation windows.

## Checkpoint — Layer-0 HistoryViewRequirement staging, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `StateBufferStream` and
`EventBufferStream` now identify exact staged state/event producers. A
`HistoryViewRequirement` stages only with a unique canonical id, matching
slice kind, positive window and an explicit effective retained horizon for
that stream. No absolute horizon ceiling is invented; the caller supplies
the composed in-memory retention snapshot. The staged result is sealed and
records the producer owner. This does not build the runtime frozen view,
certify observation coverage or wire the Layer-3 live emitter. The regression
failed at collection before implementation; seventeen focused tests passed.
Six selected mutants were killed. One concurrent full-suite run had a
Hypothesis timing-only failure in an unchanged storage test (1 failed,
4,172 passed); the isolated rerun passed all 4,173 V3 tests with seed 3145.
Ruff lint, changed-file format, mypy 216 sources and diff check passed.
Evidence: `testing/C1_HISTORY_VIEW_REQUIREMENT_STAGING.md`. No live HA test,
planning edit, push or merge. Next: derive requirements for staged live
features and implement the cycle-barrier `FrozenHistoryView` with complete
retention and observation coverage semantics.

## Checkpoint — Layer-3 live history requirement derivation, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A structurally staged
`runtime_resolvable` binding now derives one Layer-0 history requirement for
each causal aggregate or sequence feature, using the exact state/event stream,
its declared window, and a deterministic id bound to binding id, version and
feature name. As-of features need no window requirement; `analysis_only`
bindings declare no live reads. Layer-0 staging checks effective retention,
and producer owner drift since feature staging is rejected. This is metadata
only; the runtime frozen view, coverage checks and shared feature resolver
remain later work. Seven focused and 4,180 full V3 tests passed with seed
3145. Two selected mutants were killed; Ruff lint, changed-file format,
mypy 217 sources and diff check passed. Evidence:
`testing/C1_LAYER3_LIVE_HISTORY_REQUIREMENTS.md`. No live HA test, planning
edit, push or merge. Next: wire live requirements into generation admission
and build the cycle-barrier `FrozenHistoryView`.

## Checkpoint — CA4-159 event claim admission guard, 2026-10-26

Planning `b74eb49b` stayed clean/read only. An O(1) exact event-claim guard
now rejects undeclared `(fact_type, where)` pairs and wrong owner ids before
an append owner is invoked. A rejected claim increments an in-memory
`(producer_id, code)` diagnostic with a bounded hashed offending reference
and last canonical instant. This is a prerequisite, not global runtime
enforcement: generation/source authority, event-family deduplication and
buffer/queue delivery still need an integrated producer port. Seven focused
tests and 4,201 full V3 tests passed with seed 3145. Three selected mutants
were killed; Ruff lint, changed-file format, mypy 219 sources and diff check
passed. Evidence: `testing/C1_CA4159_EVENT_CLAIM_ADMISSION.md`. No live HA
test, planning edit, push or merge. Next: bind the guard into the active
generation's event append port and finish declarations from Layer 4/5/6/7.

## Checkpoint — Layer-0 frozen history projection, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A pure `FrozenHistoryView`
projection now takes staged requirements and caller-certified captured
records at one `CycleInputBarrier`, validates exact streams and append-order
fences, then exposes immutable slices through consumer-scoped readers. An
incomplete capture yields `None`; a complete empty event window yields `()`;
a complete state window requires its at-or-before-start value. Event captures
exclude the open left boundary `(T-window,T]`, while state captures allow at
most one strict predecessor plus same-instant start transitions. This module
cannot itself certify observation coverage, source-age gaps or eviction:
runtime buffer capture, an EventBuffer and coordinator distribution remain
to wire. Fourteen focused and 4,201 full V3 tests passed with seed 3145.
Five selected mutants were killed; Ruff lint, changed-file format, mypy 219
sources and diff check passed. Evidence:
`testing/C1_FROZEN_HISTORY_VIEW_PROJECTION.md`. No live HA test, planning
edit, push or merge. Next: implement the buffer/coverage capture owner and
connect it at the cycle input barrier to the staged requirement union.

## Checkpoint — Layer-0 event occurrence buffer, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `EventOccurrenceBuffer` now
retains already authorized, ordered event facts by exact stream, preserving
repeated same-instant occurrences. Each stream receives the larger of the
15-minute default and its declared horizon. Explicit off-path maintenance
evicts at the open left boundary `(T-window,T]`; raw snapshots stay immutable
and never imply observation completeness. Append rejects unregistered streams,
non-event candidates, order/cycle-time regressions and events predating the
maintenance clock without mutating retained state. The regression failed at
collection before implementation; 21 focused and 4,222 full V3 tests passed
with seed 3145. Three selected mutants were killed; Ruff lint, changed-file
format, mypy 220 sources and diff check passed. Evidence:
`testing/C1_EVENT_OCCURRENCE_BUFFER.md`. No live HA test, planning edit,
push or merge. Next: compose shared buffer requirements, then connect event
claim admission, the buffer and durable queue under an active generation.

## Checkpoint — Layer-0 buffer requirement composition, 2026-10-26

Planning `b74eb49b` stayed clean/read only. Every exact state/event producer
stream now receives the 15-minute default in an immutable staged horizon
plan. Positive `BufferRequirement`s extend only their registered stream to
the largest declared horizon; there is no global numeric ceiling. The plan
feeds both short-term buffers and `HistoryViewRequirement` staging, so all
three use one effective retention snapshot. Six focused and 4,228 full V3
tests passed with seed 3145. Three selected mutants were killed; Ruff lint,
changed-file format, mypy 221 sources and diff check passed. Evidence:
`testing/C1_BUFFER_REQUIREMENT_STAGING.md`. No live HA test, planning edit,
push or merge. Next: wire the composed plan and event claim guard into a
generation-scoped append owner; establish observation/retention completeness
before freezing the active barrier's history view.

## Checkpoint — CA4-159 system.health exact event declaration, 2026-10-26

Planning `b74eb49b` stayed clean/read only. The final composed registry
candidate now always includes the exact `system.health` event declaration at
`casa` with owner `layer6.system_health`, independent of Room or Actuator
configuration. A Layer-3 event slot resolves that location and rejects a
registered room for the same fact type. The two changed regression assertions
failed before implementation; 21 focused and 4,230 full V3 tests passed
with seed 3145. Two selected mutants were killed; Ruff lint, changed-file
format, mypy 221 sources and diff check passed. Evidence:
`testing/C1_CA4159_SYSTEM_HEALTH_EVENT_DECLARATION.md`. No live HA test,
planning edit, push or merge. Next: remaining Layer-4/5/6/7 owner-derived
event declarations and the active generation event append port.

## Checkpoint — Layer-0 frozen history buffer capture, 2026-10-26

Planning `b74eb49b` stayed clean/read only. An adapter now copies each
staged state/event requirement from the two exact short-term buffers at one
`CycleInputBarrier`, selecting the latest strict state predecessor plus
in-window transitions or the event occurrences in the open-start interval.
It rejects post-barrier records and ordinal overruns, requires an explicit
retention/observation verdict for every requirement, and freezes immutable
consumer-scoped views. Missing state seed or incomplete coverage yields
`None`; a complete empty event stream remains `()`. This does not itself
certify the supplied coverage: the continuity owner still must provide it
and the coordinator must call/distribute the capture at the barrier. Six
focused and 4,236 full V3 tests passed with seed 3145. Three selected
mutants were killed; Ruff lint, changed-file format, mypy 222 sources and
diff check passed. Evidence: `testing/C1_FROZEN_HISTORY_BUFFER_CAPTURE.md`.
No live HA test, planning edit, push or merge. Next: build the coverage
certifier from process/stream gaps and effective buffer retention, then wire
this adapter into the active cycle barrier.

## Checkpoint — CA4-159 generation-fenced event cycle ingress, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A cycle-bound event ingress now
requires the coordinator's active captured generation and the same composed
claim inventory, checks the exact event key before allocating shared order,
then prepares one event and forwards it synchronously to the exact buffer
and a typed ordered delivery callback. An undeclared key increments the §10
producer diagnostic without consuming an order. Missing buffer stream or
delivery failure blocks the port; the caller still owns continuity-gap
handling. Source/actor authority and event-family deduplication remain with
trusted producer adapters, and concrete loss-free queue wiring is pending.
The new public coordinator cycle check permits the pre-claim generation
fence. Fifty-six focused ingress/claim/coordinator and 4,243 full V3 tests
passed with seed 3145. Three selected mutants were killed; Ruff lint,
changed-file format, mypy 223 sources and diff check passed. Evidence:
`testing/C1_CA4159_EVENT_CYCLE_INGRESS.md`. No live HA test, planning edit,
push or merge. Next: bind Layer-0 manual-control and other event producers
to the port, connect their delivery owner and gap handling, and finish the
remaining CA4-159 producer declarations.

## Checkpoint — CA4-159 Layer-4 casa transition declaration prerequisite, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `StagedCasaTransitionAdapter`
now accepts only the reviewed `casa_occupancy`/`occupancy@casa` or
`presence`/`presence@casa` pairing. Its pure declaration helper emits only
the two corresponding reviewed episode types, at the exact casa Location,
using the staged state output owner; empty/absent adapters emit nothing.
The helper is not called by an active semantic generation because Layer-4
staging is not implemented yet. This is a prerequisite, not an activated
producer. The regression failed at collection before implementation; 12
focused and 4,273 full V3 tests passed at seed 3145 (the full suite also
included concurrent manual-control and history-coverage files). Five
selected mutants were killed; Ruff lint/format, mypy 226 sources and diff
check passed. Evidence:
`testing/C1_CA4159_SEMANTIC_TRANSITION_DECLARATIONS.md`. No live HA test,
planning edit, push or merge. Next: build the Layer-4 semantic generation
staging that validates and installs the corresponding output claims and
transition adapters, then compose these exact events in the same Layer-0
generation.

## Checkpoint — Layer-0 in-process history window coverage, 2026-10-26

Planning `b74eb49b` stayed clean/read only. Added a pure certification port
for staged short-term history requirements. It combines the owner's explicit
in-process observation start, process and exact-stream gap snapshots, and
metadata trust with effective buffer horizons and the state start seed.
Accepted unavailable state transitions form required-stream gaps. The event
window uses an open left edge, so an empty event slice is complete only after
continuity is certified. This port does not acquire durable acknowledgements,
prove that caller-supplied gap inventories are exhaustive, or call the active
cycle barrier owner yet. Fifteen focused and 4,273 full V3 tests passed with
seed 3145 (the full suite included concurrent Layer-4 and manual-control
changes). Four selected mutants were killed; Ruff lint/format, mypy 226
sources and diff check passed. Evidence:
`testing/C1_HISTORY_WINDOW_COVERAGE.md`. No live HA test, planning edit,
push or merge. Next: wire the continuity snapshot and certification into the
active barrier capture owner; ensure pending/unacknowledged boundaries fail
closed before distributing a frozen view.

## Checkpoint — Layer-0 manual-control event producer, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A cycle-bound producer now
materializes the exact three-field `actuator.manual_control` event from a
caller-verified edge and staged Actuator channel. It assigns redacted
`user_response` provenance for authenticated users or approved physical
control, never accepts an externally supplied FactSource, and deduplicates
only this event family by `control_edge_id`. An identical retry consumes no
order; a conflicting use of the id is a producer-contract error. A retry
after the active cycle ends is rejected by the event ingress fence. The
producer does not itself authenticate HA command origin, verify a physical
adapter, mint edge identities, or record a continuity gap on delivery failure;
those remain with the future trusted ingress/coordinator. Eleven focused
manual-control and 4,275 full V3 tests passed with seed 3145. Four selected
mutants were killed; Ruff lint, changed-file format, mypy 226 sources and
diff check passed. Evidence: `testing/C1_MANUAL_CONTROL_EVENT.md`. No live
HA test, planning edit, push or merge. Next: implement the normalized
observation edge and trusted HA/physical origin check, then bind it to this
producer and the loss-free cycle owner with gap handling.

## Checkpoint — CA4-159 semantic casa claim composition, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A staging bridge now takes
previously validated typed casa transition adapters and composes their exact
state claims, FactTypeClaims and four reviewed event declarations in one
Layer-0 candidate pass. It preserves existing base claims, rejects duplicate
or conflicting state/event owners, and classifies removal against an exact
Layer-3 event consumer as breaking. It does not validate the Layer-4
definition/DAG or activate a semantic generation. Ten focused and 4,323
full V3 tests passed with seed 3145. Four selected isolated mutants were
killed; Ruff lint/changed-file format, mypy 228 sources and diff check
passed. Evidence: `testing/C1_CA4159_SEMANTIC_CASA_CLAIM_COMPOSITION.md`.
No live HA test, planning edit, push or merge. Next: implement Layer-4
definition and DAG staging, then install this candidate with that generation.

## Checkpoint — active-cycle frozen history view, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `Layer01CycleRunner` now calls
the in-process window certifier and exact buffer capture at its already
captured input barrier, through an explicit continuity snapshot port. One
successful consumer-scoped view is pinned for the lease; retries return the
same object and cannot see later appends. A failed read publishes nothing;
changed declarations, reentrant lease closure and stale lease fail closed.
The caller still owns an exhaustive truthful process/stream gap snapshot,
serializes this call with append/maintenance, and must exclude pending
durable boundaries from completeness. Eight focused and 4,323 full V3 tests
passed with seed 3145. Three selected mutants were killed; Ruff lint,
changed-file format, mypy 228 sources and diff check passed. Evidence:
`testing/C1_CYCLE_HISTORY_VIEW.md`. No live HA test, planning edit, push or
merge. Next: implement the continuity snapshot owner with pending-boundary
trust and connect fresh HA intake before distributing this view.

## Checkpoint — normalized Actuator observation edge, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A process-local normalizer now
accepts caller-validated canonical channel facets and a closed origin/proof
class. A first available report is a baseline; identical reports emit no
edge; changed facets mint one opaque edge id with an exact sorted changed
set and strictly increasing per-channel revision. Marking unavailable starts
a new epoch whose first report is again a baseline. The trusted HA/core
adapter must still verify channel binding, facets and origin before calling
this module; a constructed proof-class record alone grants no authority.
Twenty-five focused and 4,323 full V3 tests passed with seed 3145. Four
selected isolated mutants were killed; Ruff lint/changed-file format, mypy
228 sources and diff check passed. Evidence:
`testing/C1_ACTUATOR_OBSERVATION_EDGE.md`. No live HA test, planning edit,
push or merge. Next: implement the trusted HA direct-command/physical
boundary and link verified manual edges to the redacted event producer.

## Checkpoint — exact event binding to loss-free cycle delivery, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `LossFreeCycleOwner` can now
bind a generation-scoped exact `EventCycleIngress` for its own cycle id,
forwarding prepared events synchronously to its queue/accounting inventory.
It rejects a mismatched cycle id or blocked owner before exposing a port.
An integration test verifies that two equal-payload, separately admitted
events pass the exact claim guard and short-term buffer, retain distinct
orders, and commit as two SQLite rows in one sealed cycle. An undeclared
Location yields a diagnostic without an order or queue item. This binding
grants no HA source authority; a failed forward still requires the
coordinator to mark observation incomplete. Five focused and 4,323 full V3
tests passed with seed 3145. Three selected mutants were killed; Ruff
lint/changed-file format, mypy 228 sources and diff check passed. Evidence:
`testing/C1_LOSS_FREE_EVENT_BINDING.md`. No live HA test, planning edit,
push or merge. Next: wire trusted producer adapters and explicit
delivery-failure gap accounting before claiming end-to-end CA4-159 runtime
enforcement.

## Checkpoint — Layer-4 exact semantic DAG staging, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A pure staging prerequisite now
orders previously validated semantic state outputs by their exact same-cycle
upstream claim keys. It rejects duplicate resolver IDs, duplicate output
claims, duplicate or absent exact dependencies and cycles; independent nodes
tie-break by `resolver_id`. The result freezes the ordered nodes and exact
producer index. It does not yet validate core kind, value/parameter schemas,
lower Layer-2 bindings, signal routing, previous-cycle declarations or
activate a semantic generation. Thirteen focused tests and the shared 4,350
test V3 suite passed with seed 3145; four selected isolated mutants were
killed. Ruff lint/format, mypy 231 sources and diff check passed. Evidence:
`testing/C1_LAYER4_SEMANTIC_DAG_STAGING.md`. No live HA test, planning edit,
push or merge. Next: stage frozen core resolver definitions and typed input
bindings, then compose the complete semantic candidate atomically.

## Checkpoint — in-process continuity snapshot, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `InProcessContinuity` now owns
typed process and exact stream gap boundaries for the `FrozenHistoryView`
continuity port. Before caller-validated fresh intake, it cannot attest
process continuity; open or closed-but-unacknowledged boundaries fail closed
in their respective scope. Matched acknowledgements retain the gap extent,
and metadata invalidation remains sticky. A gap closed after an earlier
barrier is clipped with that barrier included. Nine focused and 4,352 full V3
tests passed with seed 3145. Four selected mutants were killed; Ruff lint,
changed-file format, mypy source and diff check passed. Evidence:
`testing/C1_IN_PROCESS_CONTINUITY.md`. The trusted HA/producer adapters must
still report all boundaries, validated fresh intake and matched settlement;
pruning needs a staged horizon proof. No live HA test, planning edit, push or
merge. Next: wire those trusted reporters before using this owner to certify
complete runtime history.

## Checkpoint — normalized manual-control edge bridge, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A narrow bridge now accepts a
normalized changed Actuator edge and a caller-verified origin proof. Only
`manual` origins emit the redacted `actuator.manual_control` event: direct
authenticated commands require `UserActor`, while approved physical
controls require no user actor. It passes the exact edge id and observation
instant into the cycle-bound producer, making the event and future channel
state projection joinable without promoting external/unknown changes to
manual evidence. The trusted HA/core adapter still must authenticate the
origin and mint the edge; this bridge does not grant authority from a public
record. Eighteen focused and 4,352 full V3 tests passed with seed 3145.
Four selected mutants were killed; Ruff lint/changed-file format, mypy 231
sources and diff check passed. Evidence: `testing/C1_MANUAL_EDGE_BRIDGE.md`.
No live HA test, planning edit, push or merge. Next: implement the trusted
direct-command/physical adapter and pair channel-state projection with this
event in one active cycle, including delivery-failure gap accounting.

## Checkpoint — Layer-4 fixed casa definition staging, 2026-10-26

Planning `b74eb49b` stayed clean/read only. The three fixed, signal-free
casa semantic kinds now stage exact scope, registered kind/version, closed
parameters, exact ordered input slots and `FactValueContract`s against a
caller-supplied candidate Layer-2 contract inventory and enabled semantic
outputs. `occupied_without_residents` depends on this candidate's two
same-cycle casa claims; the existing DAG orders it after both. Disabled
definitions contribute no claim, and the two approved casa transition
adapters attach only to the corresponding staged outputs. The trusted
caller must supply a truthful Layer-2 inventory; this helper does not yet
stage activity profiles, signals, fingerprints or an active generation.
Sixteen focused and 4,374 shared full V3 tests passed with seed 3145; four
selected isolated mutants were killed. Ruff lint/format, mypy 232 sources
and diff check passed. Evidence:
`testing/C1_LAYER4_CASA_DEFINITION_STAGING.md`. No live HA test, planning
edit, push or merge. Next: derive the candidate Layer-2 contract inventory
from the composed registry, then stage the remaining core resolver kinds,
signal routing and complete atomic semantic generation.

## Checkpoint — continuity anchor from complete fresh intake, 2026-10-26

Planning `b74eb49b` stayed clean/read only. `InProcessContinuity` now binds
one staged generation at construction and establishes observation only from
`CompleteIntakeEvidence` for that generation. It rejects a bare input
barrier and stale-generation evidence without changing continuity; explicit
`available=False` results still count as complete intake. The collector's
health and exact binding checks remain the source of that bounded evidence.
Forty-five focused and 4,374 full V3 tests passed with seed 3145. Six
selected mutants were killed; Ruff lint/changed-file format, mypy 232
sources and diff check passed. Evidence:
`testing/C1_CONTINUITY_FRESH_INTAKE.md`. The HA adapter must still prove
physical freshness and active-generation identity, and wire every gap and
matched durable settlement before the owner can certify complete history.
No live HA test, planning edit, push or merge. Next: connect the trusted HA
intake adapter to this owner and the cycle runner's continuity reader.

## Checkpoint — event forwarding failure invalidates continuity, 2026-10-26

Planning `b74eb49b` stayed clean/read only. The concrete loss-free event
binding now requires an `InProcessContinuity` owner. Once an exact event
claim is accepted, buffer or queue forwarding failure blocks the port and
invalidates that exact stream's metadata trust; if the continuity inventory
does not track the stream, process metadata trust is invalidated. An
undeclared claim remains a diagnosed no-order rejection and does not change
trust. A failed event may already be in the short-term buffer, but the
corresponding frozen history window cannot be certified complete. Seven
focused storage tests, seven existing ingress tests and 4,374 full V3 tests
passed with seed 3145. Two selected mutants were killed; Ruff lint,
changed-file format, mypy 232 sources and diff check passed. Evidence:
`testing/C1_EVENT_DELIVERY_FAILURE_CONTINUITY.md`. No live HA test,
planning edit, push or merge. Next: wire truthful HA/producer gap reporters
and matched durable settlement; then use this owner for active-cycle history
coverage and verify a failed forwarding interval end to end.

## Checkpoint — Layer-4 exact indirect-signal route staging, 2026-10-26

Planning `b74eb49b` stayed clean/read only. A pure staging prerequisite now
accepts trusted frozen Layer-3 indirect-assistance contract projections and
staged Layer-4 signal consumers. It permits only the four approved initial
contract/type/kind/claim-parameter/assertion/confidence/scope combinations
and compiles an immutable O(1) index by exact kind, canonical claim
parameters and Location. Duplicate contracts or targets, unauthorized scope
and explicitly declared consumers without an approved matching contract
reject the candidate. An installed contract with no staged consumer creates
no route. This does not validate live signal payloads, TTL, artifact/freshness
gates, expiry jobs, priorities or activate a semantic generation; the caller
must supply truthful frozen inventories. Fourteen focused and 4,397 shared
full V3 tests passed with seed 3145; four isolated mutants were killed.
Ruff lint/format, mypy 234 sources and diff check passed. Evidence:
`testing/C1_LAYER4_SIGNAL_ROUTE_STAGING.md`. No live HA test, planning
edit, push or merge. Next: stage the remaining room and activity resolver
definitions, then bind their validated signal slots through this route
index in one atomic semantic candidate.

## Checkpoint — input barrier after complete HA intake, 2026-10-26

Planning `b74eb49b` stayed clean/read only. The prior active-intake port
accepted a `CycleInputBarrier` before reading HA bindings, which could
mislabel a pre-read barrier as complete intake. `collect_active_intake` now
takes a cycle id and captures the barrier only after every staged binding
has a current-cycle availability result, source health is valid before and
after reads, and active inventory identity remains stable. It rechecks
inventory identity after capture and rejects a foreign-cycle barrier.
Returned `CompleteIntakeEvidence` can establish `InProcessContinuity` for
that generation. Thirty-seven focused and 4,397 full V3 tests passed with
seed 3145. Three selected mutants were killed; Ruff lint/changed-file
format, mypy 234 sources and diff check passed. Evidence:
`testing/C1_POST_READ_INTAKE_BARRIER.md`. The trusted owner still must use
`Layer01CycleRunner.capture_after_intake(lease)` as the capture callback,
prove actual HA freshness and wire exhaustive gap reporters before handing
the continuity snapshot to `frozen_history_view`. No live HA test, planning
edit, push or merge. Next: build that cycle-bound adapter and verify frozen
history fails closed across a reported gap or failed forwarding.

## Checkpoint — exact Actuator channel-state claims, 2026-10-26

Planning `b74eb49b` stayed clean/read only. The composed registry candidate
now declares one exact `actuator.channel_state.<digest>` state stream per
staged Actuator channel at the Actuator Location under
`layer0.channel_observation`. The full lowercase SHA-256 digest uses
RFC-8785 canonical JSON of `[actuator_id, controlled_channel]`; a duplicate
digest rejects staging. Empty channel inventories add no claim. This makes
the durable channel history source visible to exact dependency staging but
does not yet publish its values or authenticate HA observations. The
registry regression failed before the composition change and passed after.
Six helper/regression, 28 registry/impact focused, and 4,397 shared full V3
tests passed with seed 3145. Three selected mutants were killed; Ruff
lint/changed-file format, mypy 234 sources and diff check passed. Evidence:
`testing/C1_ACTUATOR_CHANNEL_STATE_CLAIMS.md`. No live HA test, planning
edit, push or merge. Next: project the bounded canonical channel-state value
from trusted normalized observations in the active cycle, paired with a
verified manual-control event when applicable.

## Checkpoint — room occupancy definition staging, 2026-10-27

Planning `b74eb49b` stayed clean/read only. The fixed Layer-4
`room_occupancy` definition now stages one exact categorical `occupancy`
claim per registered room. It validates the registered kind/version,
scope, closed parameters and the same-room boolean Layer-2
`occupancy.physical` binding against a caller-supplied candidate contract
inventory. Disabled definitions add no claim; duplicate resolver ids or
outputs reject. Optional indirect-signal route, runtime resolution and
atomic semantic generation still need integration. Eleven focused and
4,416 full V3 tests passed with seed 3145; three selected mutants were
killed. Ruff lint/format, mypy 236 sources and diff check passed. Evidence:
`testing/C1_LAYER4_ROOM_OCCUPANCY_STAGING.md`. No live HA test, planning
edit, push or merge. Next: stage the four activity profiles and compose
all Layer-4 definitions with exact signal routes in one candidate.

## Checkpoint — cycle-bound intake and history bridge, 2026-10-27

Planning `b74eb49b` stayed clean/read only. A cycle bridge now reads the
active staged inventory under one lease, captures the input barrier after
the complete healthy read, establishes same-generation continuity from
that evidence and freezes declared history at that exact barrier. It
rejects foreign-cycle evidence and passes the exact staged stream set to
the continuity snapshot. A reported process gap fails the frozen history
read closed. The trusted caller must still prove HA freshness, report all
gap boundaries, serialize buffer updates and settle durable metadata.
Eight focused and 4,416 full V3 tests passed with seed 3145; three
selected mutants were killed. Ruff lint/format, mypy 236 sources and diff
check passed. Evidence: `testing/C1_CYCLE_INTAKE_BRIDGE.md`. No live HA
test, planning edit, push or merge. Next: bind this bridge to the real
HA/core owner and verify failed forwarding plus durable settlement end to
end.

## Checkpoint — pure bounded Actuator channel-state projection, 2026-10-27

Planning `b74eb49b` stayed clean/read only. A pure `ChannelStateProjector`
now projects exact staged channel claims and Layer-1-bounded values from
canonical observations and normalized physical edges. Initial/re-seed
candidates use the supplied barrier instant, empty changed facets and no
control edge id; changed candidates preserve the normalized edge instant
and expose a join id only for verified manual origin; unavailable candidates
have no value. This block does not admit, order or persist a fact. The current
`StateAcceptanceCoordinator` and `StateTransitionBuffer` still assume one
instant per cycle, while Layer 0 §3.5 permits edge instants earlier than the
barrier. That cross-module path must be corrected before activating the
projection or pairing a manual event in the durable batch. Forty-five focused
and 4,439 shared full V3 tests passed with seed 3145. Four selected isolated
mutants were killed; Ruff lint/format, mypy module and diff check passed.
Evidence: `testing/C1_ACTUATOR_CHANNEL_STATE_PROJECTION.md`. No live HA test,
planning edit, push or merge. Next: implement the §3.5 ordered multi-instant
cycle admission/buffer path, then bind this projection and the verified
manual-control event to it.

## Checkpoint — clock-gap intents in hot continuity, 2026-10-27

Planning `b74eb49b` stayed clean/read only. A bounded bridge now projects
each independent `ClockGapOwner` correction into `InProcessContinuity` before
hot-history certification. Opening and closing intents become visible
immediately; metadata stays untrusted until both exact SQL boundary receipts
have settled. Repeated sync is idempotent, while a lost or inconsistent
owner correction invalidates process metadata. A later event window was
incomplete with pending closing metadata and complete after both receipts.
Twenty focused and 4,439 shared full V3 tests passed with seed 3145; three
selected mutants were killed. Ruff lint/format, mypy 239 sources and diff
check passed. Evidence: `testing/C1_CLOCK_GAP_HOT_CONTINUITY.md`. The
coordinator must serialize and invoke `sync` before freezing history; HA
freshness, process-interruption closure, source-age and queue-overflow gap
reporting remain separate. No live HA test, planning edit, push or merge.
Next: wire this bridge into the active coordinator and add the remaining
truthful gap reporters before certifying complete hot history.

## Checkpoint — exact Layer-2 contracts for semantic staging, 2026-10-27

Planning `b74eb49b` stayed clean/read only. A semantic staging adapter now
freezes the staged registry candidate's exact Layer-2 value-contract map
and verifies that its keys match every Layer-2 state claim. The result is
immutable and detached; Layer-0 Actuator channel-state claims cannot be
silently treated as Layer-2 inputs. An absent, extra or wrong-type contract
rejects the handoff. Five focused and 4,439 shared full V3 tests passed
with seed 3145; three selected isolated mutants were killed. Ruff
lint/format, mypy 239 sources and diff check passed. Evidence:
`testing/C1_LAYER2_SEMANTIC_CONTRACT_INVENTORY.md`. No live HA test,
planning edit, push or merge. Next: pass this inventory into the casa and
room definition stagers when composing an atomic semantic candidate.

## Checkpoint — ordered multi-instant cycle admission, 2026-10-27

Planning `b74eb49b` stayed clean/read only. `Layer01CycleRunner` now binds
the coordinator to `CycleTick.previous_when`, including the durable floor
on the first post-restart cycle; a mismatched clock/coordinator floor
rejects begin. State and event admission preserve exact nondecreasing
fact instants within `(previous_cycle_instant, cycle_instant]`, and both
short-term buffers retain distinct instants in shared append order.
`normalize_ingress_instant` floors stale source times to previous + 1 µs
and preserves assigned ingress order even when an edge produces no fact.
Future source times and direct out-of-interval or regressive facts reject.
The existing fusion deadline fixtures now seed their fresh clocks from
the prior cycle. One regression failed before the implementation because
`accept` had no `when` parameter. 128 focused and 4,459 shared full V3
tests passed with seed 3145; seven isolated mutants were killed. Ruff
lint/format, mypy 240 sources and diff check passed. Evidence:
`testing/C1_MULTI_INSTANT_CYCLE.md`. No live HA test, planning edit, push
or merge. Next: bind the pure Actuator channel projection and verified
manual-control event to the same normalized edge instant and ordered
durable cycle batch.

## Checkpoint — four initial activity definition shapes, 2026-10-27

Planning `b74eb49b` stayed clean/read only. A pure Layer-4 prerequisite
now stages `cooking`, `sleeping`, `relax` and `working` as independent
room-scoped `activity.<id>` state claims under the registered `activity`
kind/version. It checks exact claim parameters, candidate input value
contracts and same-room semantic occupancy, with optional boolean direct
sleep-session anchor. The three indirect profiles expose potential exact
signal targets; a composer must pass only installed optional contracts to
route staging, so a direct sleeping anchor does not depend on a signal
contract. DAG nodes retain their occupancy dependencies for later atomic
composition. The current Layer-2 `(fact_type, Location)` inventory can
represent only one cooking heat-source anchor per room; planning is deciding
how §9.4's multiple same-room anchors should be identified. This block
admits the one-anchor case and does not invent source suffixes. It does not
evaluate activities or activate a generation. Thirty-seven focused and
4,459 shared full V3 tests passed with seed 3145; four selected mutants
were killed. Ruff lint/format, mypy 240 sources and diff check passed.
Evidence: `testing/C1_LAYER4_ACTIVITY_DEFINITION_STAGING.md`. No live HA
test, planning edit, push or merge. Next: compose these nodes with the room
occupancy producer and installed signal routes; extend cooking staging
after the planning decision on exact multi-source identity.

## Checkpoint — CA4-160 and semantic static candidate, 2026-10-27

Planning `e1fc0acc` remained read only. The CA4-160 reconciliation row above
records the stable per-source cooking namespace. Sensor and Fusion staging
require the `appliance.cooking_heat_source_active.<id>` suffix to equal the
producer's stable `sensor_id` or `fusion_id`, with Room scope and boolean
contract. The Layer-4 cooking definition accepts one or more distinct exact
same-room anchors. The new pure semantic static candidate composes casa,
room-occupancy and activity claims against exact Layer-2 contracts into one
typed DAG, attaches casa transition adapters and resolves installed optional
signal routes. It has no evaluator or generation activation authority.

An Actuator admission bridge binds the pure channel-state projection to
generation-fenced fixed-source claims during an active cycle and preserves
the projection's assigned instant. Its caller still must pair an authenticated
manual event and forward the ordered durable batch. Regression-first focused
tests passed; 4,493 shared V3 tests passed with seed 3145. Four semantic,
three Layer-2 cooking, seven activity and three Actuator selected mutants
were killed. Ruff, mypy on 243 sources and `git diff --check` passed. Evidence:
`testing/C1_SEMANTIC_STATIC_CANDIDATE.md`,
`testing/C1_CA4_160_COOKING_HEAT_SOURCE_STAGING.md`,
`testing/C1_LAYER4_ACTIVITY_DEFINITION_STAGING.md` and
`testing/C1_ACTUATOR_CHANNEL_STATE_ADMISSION.md`. No live HA test, planning
edit, push or merge. Next: activate a semantic generation with the composed
claim graph and finish authenticated manual-event pairing at the cycle owner.

## Checkpoint — consumer impact, semantic ports and Actuator cycle pairing, 2026-10-27

Planning `e1fc0acc` stayed clean/read only. A Layer-2 consumer-impact wrapper
now composes active/candidate producer signatures with transitive Fusion
impact, so the caller cannot omit changed upstream source keys. CA4-160 exact
per-source removal and a value-contract change classify as breaking. A
semantic staging pass combines Layer-2/Layer-4 state and event inventories,
checks the manifest's Layer-2 generation id/fingerprint and supplied Layer-4
fingerprint, and prepares fenced Layer-4 fixed-source ports. It does not
compute per-resolver fingerprints or prepare Layer-2 ports for an active swap;
those must come from trusted definition and generation owners.

An Actuator cycle owner now forwards channel-state transitions and verified
manual-control events to one ordered loss-free batch, preserving the normalized
edge instant and join id. The queue, pending-fact and SQLite batch path admit
nondecreasing fact instants within a cycle. A shared-suite regression exposed
an `InFlightEvictionOwner` bug: it checked only the first fact against the
barrier. It now tracks the last fact, permits an interior-only cycle and
rejects any later fact beyond the barrier. Other overflow, frozen-history
and coverage same-instant assumptions remain for a separate §3.5 sweep.

The focused tests passed (39 consumer impact, 38 semantic subset, 225
Actuator/queue/storage subset); 3, 6 and 5 selected mutants respectively
were killed. The shared V3 suite passed 4,513 tests with seed 3145. Ruff,
mypy on 246 sources and `git diff --check` passed. Evidence:
`testing/C1_REGISTRY_FACT_CONSUMER_IMPACT.md`,
`testing/C1_SEMANTIC_STATE_GENERATION_STAGING.md` and
`testing/C1_ACTUATOR_OBSERVATION_CYCLE_OWNER.md`. The development plan's
stale Sensor/Fusion archive-decode note was corrected. No live HA test,
planning edit, push or merge. Next: finish semantic fingerprint ownership
and composed generation activation, and sweep remaining multi-instant
continuity/overflow paths before claiming complete hot history.
