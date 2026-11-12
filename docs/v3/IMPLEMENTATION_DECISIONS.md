# V3 implementation decisions

Approved, still-valid **implementation** decisions for the V3 worktree, followed by the
choices that were evaluated and rejected or superseded. Normative product behavior is
owned by the planning layer specs, never by this file; an entry here only records how
the implementation satisfies them, or a process rule the developer approved. Source
references point into `archive/WORKING_CONTEXT_2026-10-13_to_2026-10-27.md`
(abbreviated `WC-archive`).

Add an approved entry only after explicit developer approval. When a decision is
superseded or a proposal is rejected, move it to "Rejected and superseded choices" in
the same commit, with the reason and the condition (if any) for reopening it. Before
proposing an alternative, check that section: re-proposing a rejected choice requires
new evidence that meets its reopening condition. A proposal awaiting approval belongs
in `WORKING_CONTEXT.md` under "Open decisions", not here.

## Process

| ID | Decision | Date | Source |
|---|---|---|---|
| P-01 | Clean start: V3 is built from scratch in this worktree. The V2 runtime, tests, CI and scripts are removed; V2 stays in its own workspace/history as reference. Small pure V2 functions may be assessed individually; no V2 runtime dependency and no V2 migration. | 2026-10-13 | WC-archive "Current task and approved decisions" |
| P-02 | Package boundary: `custom_components/heima/v3/` with `contracts/`, `runtime/`, `storage/`, `adapters/ha/`. Domain contracts import nothing from Home Assistant; HA objects stay in `adapters/ha/`. Package initializers are inert (no test namespace shim). | 2026-10-13 | same |
| P-03 | Environment: workspace-local native arm64 CPython 3.14.5 (uv), `.venv-v3`, hash-pinned tooling and runtime requirements, dedicated `pytest-v3.ini`/`ruff-v3.toml`/`mypy-v3.ini`. Reproduction in `TEST_ENVIRONMENT.md`. | 2026-10-13 | same; `TEST_ENVIRONMENT.md` |
| P-04 | Testing: behavioral tests for every change; regression-first for bugs. The five techniques (decision tables, BVA, MC/DC, property-based, mutation) apply under the proportional-rigor rule P-14. Numerical coverage/mutation thresholds are not decided. | 2026-10-13, amended 2026-10-28 | same; P-14 |
| P-05 | Commit rule: after each completed, verified code block, commit its code, tests, evidence and handoff without asking again. Never commit unfinished or failing work as complete. Push, merge and deploy each need separate authorization. The Git/deployment sections of `DEVELOPMENT_POLICY.md` remain unapproved proposals. | 2026-10-16 | `AGENTS.md` |
| P-06 | The planning worktree is read-only for the implementation agent. A spec gap or contradiction is written up as a note in `clarifications/` (or the working context) for the developer/Claude; the code never chooses the missing rule silently. | 2026-10-14 | WC-archive clock/weekly checkpoints |
| P-08 | A2 is completed to the Layer 0 specification, including admission during uncertain writes and bounded accounting metadata. | 2026-10-20 | WC-archive "A2 exact predecessor proof" |
| P-09 | Hardware portability: AtJob/timer correctness must hold from Raspberry Pi to desktop. No hardware-specific rounding, grace period, lateness discard or queue limit is added without a decision. Local measurements are never claimed as Pi certification or a latency bound. | 2026-10-14 | WC-archive "Hardware portability steering" |
| P-10 | Live verification uses only the isolated HA V3 lab instance; never the production HA or V2. A lab probe of an adapter is not evidence of an active cycle, complete intake or gap closure. | 2026-10-19 | `DEVELOPMENT_PLAN.md` (confirmed with P-07) |
| P-11 | Every commit carries a DCO sign-off (`git commit -s`). This approves only the sign-off; the other Git/deployment rules in `DEVELOPMENT_POLICY.md` remain proposals. | 2026-10-27 | developer decision |
| P-12 | Runtime type validation only at trust boundaries, spec-owned value contracts and construction/immutability contracts; mypy owns internal types. Existing internal `TypeError` guards (≈1,400 `type(...) is` sites, ≈290 `raises(TypeError)` tests at 2026-10-28) are removed package by package. Rule text in `CODE_RULES.md`. | 2026-10-28 | developer decision (code review 2026-10-28) |
| P-13 | Code economy: no mechanism without a consumer in the same slice (a production path reachable from the HA entry point, or the staged consumer named for the current phase). Rule text in `CODE_RULES.md`. At 2026-10-28, 135 of 262 V3 modules (≈15,700 lines) were reachable only from tests and 41 (≈4,000 lines) had no production importer. | 2026-10-28 | developer decision (code review 2026-10-28) |
| P-14 | Proportional test rigor: the five techniques are required for decision, safety, authority, persistence-integrity and temporal logic. Wiring, shape-only adapters, registration plumbing and data containers need focused behavioral tests only. Amends P-04. | 2026-10-28 | developer decision (code review 2026-10-28) |
| P-15 | Drift control: `scripts/v3_code_economy.py` reports internal type guards, test-only/unimported modules, `vulture` findings, evidence-file volume and the test/production line ratio, with a stored ratchet baseline. Claude runs a read-only review with it about every 30–40 implementation commits. | 2026-10-28 | developer decision (code review 2026-10-28) |
| P-16 | Work order: integrate before extending. Steps I1 (composed first start via the `heima/v3/` websocket commands, no panel UI; Layer 3–6 real but empty), I2 (active HA cycle), I3 (core occupancy semantics), I4 (first end-to-end Reaction: room-occupancy light via direct `routine.actuation_bundle`), then I5+. C2 is no longer a separate phase. KPI: the count of test-only-reachable modules decreases per step. Plan: `DEVELOPMENT_PLAN.md`, first section. Supersedes P-07 (R-16). | 2026-10-28 | developer decision (scope review 2026-10-28) |
| P-17 | Work order after I4: I5 manual and physical control ingress (CA4-171/172), I6 minimal admin panel without the map, I7 home installation replacing V2 directly (no V2 data migrated, Layer 3 §2) with learning data collection only, I8 minimal notifications, I9 first learned proposal end to end, then I10+. Plan: `DEVELOPMENT_PLAN.md`. | 2026-11-02 | developer decision (post-I4 review 2026-11-02) |

## Fact model and codec

| ID | Decision | Date | Source |
|---|---|---|---|
| F-01 | Fact construction: immutable dataclasses and one public entry point (`build_house_fact`) taking explicit `fact_type`, `value`, `where`, `when`, `source`, `confidence`, `available` and `evidence`; it assembles `Provenance` and `HouseFact` and returns `FactBuildResult(fact, diagnostics)`. Invalid essential content rejects; invalid optional evidence becomes empty with a bounded diagnostic descriptor (never the raw payload). The builder does no logging, I/O, HA event or implicit clock read; runtime admission delivers the diagnostics. The result is local metadata, never a `HouseFact` field or persisted envelope. | 2026-10-14 | WC-archive "Fact construction API — approved by the user" |
| F-02 | Canonical serialization: RFC 8785 (JCS) via `rfc8785==0.1.4`, isolated behind `canonical_json_bytes`. Raw HA objects or arbitrary mappings never reach the library; an explicit JSON projection does. CBOR stays an option to evaluate only if measured performance problems justify it; no codec framework now. | 2026-10-14 | WC-archive "Codec direction…", "Concrete codec / freeze" |
| F-03 | Frozen payloads: private copied dicts behind `MappingProxyType`, lists deep-frozen to tuples, qualifying frozen dataclasses retained with frozen fields. Fact equality/hash use canonical content. Stable digests are SHA-256 of canonical bytes; Python `hash` is process-local only. | 2026-10-14 | same |
| F-04 | Numeric domain — spec-owned (Layer 1 §3, CA4-96); summary only, the spec wins: non-boolean int in ±(2**53−1); finite binary64 floats incl. subnormals; bool only in boolean fields; no Decimal/Fraction/complex or implicit conversions. Value violations hard-fail, evidence violations soft-fail. | 2026-10-14 | `NUMERIC_DOMAIN_HANDOFF.md` |

## Storage and persistence

| ID | Decision | Date | Source |
|---|---|---|---|
| S-01 | SQLite: one local V3 database separate from V2; one serialized writer outside the HA event loop (`SQLiteWriterHost`: dedicated worker, one active request, matched settlement before a result is returned). Atomic units: end-of-cycle facts plus `CycleCommitMarker`; notification `ready` plus its audit fact; composed configuration generation. Qualified `reaction.follow_up` preparation waits for its durable result. | 2026-10-13, 2026-10-16 | WC-archive "Current task and approved decisions"; `testing/WRITER_HOST.md` |
| S-02 | WAL with `synchronous=FULL` and the SQLite backup API are the starting design, subject to crash/performance verification. Verify the deployment's linked SQLite version against the documented WAL-reset fixes before relying on WAL. | 2026-10-13 | same |
| S-03 | Bounded retry queue uses incremental overflow indexes (latest-state refs, ordered event set, superseded min-heap); the extra metadata memory is accepted. | 2026-10-16 | WC-archive "approved incremental overflow indexes"; `QUEUE_OVERFLOW_DECISION.md` |
| S-04 | Mass eviction on a large budget shrink (~307 ms locally for 79k records) is a known, non-blocking limitation. Do not optimize further now; measure duration/frequency in HA and slower-hardware integration tests and revisit only on observed delays. | 2026-10-16 | WC-archive "Decision — defer further mass-eviction optimization" |
| S-05 | Progressive recovery after global overflow — spec-owned (Layer 0 §4.6, CA4-70; approved by the developer before incorporation); summary only, the spec wins: fresh valid producer assertions re-seed durable baselines over bounded cycle batches; admission is not acknowledgement; the global gap may close at an acknowledged fresh intake before all keys recover; unseeded keys stay unknown; global closure never revives an invalidated record. A fresh HA intake is a current read of HA state, not a forced device measurement. No generic old-state fallback. | 2026-10-13 | WC-archive "Current task and approved decisions" |

## Timing

| ID | Decision | Date | Source |
|---|---|---|---|
| T-01 | Implements Layer 0 §§3.1/3.5 (CA4-99): `AtJobScheduler` takes a paired `ExecutionClockReading(wall, cycle_instant)`: `wall` for `wall_clock` jobs, `cycle_instant` for `elapsed`. The concrete asyncio adapter guards early wake-ups with a monotonic due check; no polling or task per timer. | 2026-10-14 | WC-archive "CA4-99 execution references applied"; "Concrete monotonic adapter" |
| T-02 | Implements Layer 0 §3.1 (CA4-101): `CronEntry` is interval-only. Civil weekly occurrences use the pure `next_weekly_occurrence(pattern, now, zone)`; weekly identity is resolved at the Layer-5 activation. No generic weekly lifecycle. | 2026-10-15 | WC-archive "CA4-101 applied" |

## Manual and physical control ingress (I5)

| ID | Decision | Since | Source |
|---|---|---|---|
| D-I5-1 | The control-origin classifier reads the `State.context` of the `State` the Actuator reader already captured for the cycle; state-changed events are not buffered. A later attribute-only write with a fresh context before the cycle is covered for commands by the CA4-172 late-confirmation rule. | 2026-11-02 | developer approval (I5 decomposition) |
| D-I5-2 | `actuator.correction` (Layer 5 §6.1) is not implemented in I5: it has no consumer before correction learning (P-13). I9 uses `actuator.manual_control`. Corrections during I7 are not recorded and cannot be reconstructed later. | 2026-11-02 | developer approval (I5 decomposition) |
| D-I5-3 | `HAActiveCycle` requires its process-scoped control ingress. Tests without an HA bus use the shared `NoBusControlIngress` stand-in in `tests/v3/support/`. | 2026-11-03 | developer approval after I5a review |
| D-I5-4 | CA4-174's lab-conditional rule is confirmed: HA core `light.turn_on` with `brightness` or `brightness_pct` 0 turns the light off, so such a call expects `off`; every other `turn_on` expects `on`, as CA4-174 states. Lab evidence: a zero-brightness `turn_on` reached the device as `turn_off`. | 2026-11-03 | I5c lab, CA4-174 |

## Minimal admin panel (I6)

| ID | Decision | Date | Source |
|---|---|---|---|
| D-I6-1 | Frontend build: `lit` and `esbuild` as npm devDependencies, `package-lock.json` committed, Node pinned in `.nvmrc`; the built bundle is committed under `custom_components/heima/frontend/` (no CDN, no Node in HA). The Python core stays dependency-free. | 2026-11-03 | developer approval (I6 decomposition) |
| D-I6-2 | Frontend tests: pure logic (addresses, change-set building, rebase, form-to-payload mapping) in modules tested with `node --test`; no extra test framework, no Playwright in I6; rendering is checked in the lab. | 2026-11-03 | developer approval (I6 decomposition) |
| D-I6-3 | Backend commands in I6 are limited to the existing ones plus `reactions/descriptors` (CA4-182), the `todo` consent-request items (CA4-183) and the `overview` automations part (CA4-184); the rest of `overview`, `subscribe`, `explain`, `history` stay out (P-13). The panel reloads objects after an apply and reads health from the `heima_v3_health` HA entity. | 2026-11-03 | developer approval (I6 decomposition; revised with CA4-182..184) |
| D-I6-4 | I6 forms cover only what the lab uses: rooms, sensors, lights (Actuators), Fusion rules, Persons, `routine.actuation_bundle` Reactions and guard profiles. Openings, zones, topology, Layer 3/4/6 and extensions come later. | 2026-11-03 | developer approval (I6 decomposition) |
| D-I6-5 | The panel adopts the layout and components of the non-normative "Mappa Heima" mockup (CA4-103): header with status chips, section tabs, main area plus a 320 px inspector stacking under 900 px, automation card (status, plain "why", admin-only technical line), confirmation dialog, warning items, toast. Colours map the mockup tokens onto HA theme variables; map-only tokens wait for the map (P-13). HA's font is used, Barlow is not bundled. | 2026-11-03 | developer approval (I6 decomposition) |
| D-I6-6 | Every successor Reaction configuration generation (re-add of a retained root, or `replace`) has id `"reaction-config-" + sha256(canonical_json((reaction_id, prior durable configuration_generation_id, configuration, plan_fingerprint)))`, as `append_guard_profile_successors` does for guard profiles. The prior generation is the durable head read by `read_reaction_identity`; `read_retained_reaction_roots` returns it for each root and staging receives it through `retained_roots` in preview and apply. Generation 0 stays `sha256((reaction_id, fingerprint))`. No persisted schema or public command changes. Fixes F1 of `testing/I6GR_CLAUDE_REVIEW.md` | 2026-11-12 | developer approval (I6g-r2) |
| D-S1-1 | CA4-136 rejection of a Person still in `HouseholdConsentAuthority`: `conflict`, `field_path` of the changed field (`/household_role`, `/ha_user_id`), `None` for a removal, `params={"reference_kind": "household_consent_authority"}`; the spec fixes the rejection, not its code | 2026-11-04 | Developer |
| D-LS-1 | At a composition swap (every successor commit) `InProcessContinuity` takes the new generation id without a new intake and keeps its one `observing_since`; added streams join it, removed streams leave; every gap boundary stays (ids unique for the process lifetime, no pruning: Layer 0 §4.4 keeps a stream-gap boundary until no supported read can require it), and snapshots ignore a removed stream's boundaries because the stream can no longer be requested. What happened before an object entered Heima is not tracked. No V3 consumer reads history today (`freeze_history_view(barrier, {}, ())`) | 2026-11-05 | Developer |
| D-LS-2 | At a composition swap a live divergence hold keeps its original expiry when its Actuator's semantic fingerprint changes; the hold view takes the new fingerprint. A live hold on a removed channel raises an error (unreachable today: S1b rejects removing an Actuator a Reaction uses) | 2026-11-05 | Developer |
| D-LS-3 | At a composition swap `StateTransitionBuffer` and `EventOccurrenceBuffer` follow the Layer 0 subscription rule (planning `layer0_runtime_spec.md` line 1777) by analogy: added keys/streams start empty, removed ones lose their history, unchanged ones keep it and take the newly declared horizon (a horizon is configuration, not state); append-order state (`_last`, `_maintenance_when`) is kept. No V3 consumer reads the buffers today | 2026-11-05 | Developer |
| D-LS-4 | The Layer-2 cutover plan (`plan_layer2_cutover`, Layer 2 §2.5) is computed once in `HAActiveCycle.set_pending_composition`, against the owner's active registry, outside any cycle; the swap only applies it. Layer 2 §2.5 makes the candidate-vs-active comparison a staging-time traversal, never an evaluation-cycle computation, and keeps the hot path O(1). Computing it inside staging would add a new `ChangeSetPreview` field and a staging parameter for the same cost. | 2026-11-05 | Developer |
| D-LS-5 | With no tracked resident, the untracked `presence.household` fact (Layer 2 §2.8.1) is admitted with `coordinator.accept` through its bound producer port in the first non-deadline cycle after owner start and after each swap; write-on-change suppresses repeats within a process, and a new owner after a restart writes it once again, as the channel restart rule does (Layer 0 §5.1.1.1). The unused pre-CA4-165 builder `build_initial_unavailable_presence` is removed. Channel force-writes at a swap reuse the baseline reassertion of `actuator_observation_cycle_ingress.py` for Actuators whose semantic fingerprint changed; Sensor force-writes are automatic through the changed source fingerprint; a transitively impacted Fusion keeps its route fingerprint, so `FusionCycleOwner.run` force-asserts it explicitly (`force_reassert`, commit `3ab6bb18`). | 2026-11-05 | Developer |
| D-LS-6 | Every `LossStreamBinding.stream_ref` built in `active_cycle_configuration.py` is a pure function of its stream identity only: `<kind>.` + SHA-256 of canonical JSON `[kind, fact_type, where.key]`, where `kind` is `state` or `event`. The ref carries no producer family, so a stream keeps its ref when its producer kind changes (for example `presence.household` at `casa` moving from the untracked-presence producer to the household Fusion when the first tracked resident is added), a relocated producer gets a new ref, an unchanged stream gets the same ref after a restart, and the durable bijection in `sqlite_queue_loss.py` holds by construction with no read of persisted bindings. A terminal or bootstrap-orphan binding uses the same function, so no mapping from `FactSource` to a family exists. Specs do not fix the ref form. Existing V3 lab stores clear `loss_stream_bindings_v1` once after this change (V3-CLEAN-START). This is a registration change (AGENTS.md item 7). Amended 2026-11-06: the first form (`<family>.` prefix, commit `ad894155`) gave one stream two refs across a producer-kind change, which `validate_loss_stream_bindings` rejects. | 2026-11-06 | Developer |

## Established conventions

Working practices adopted during implementation without a separate developer approval.
They may change with a stated reason; record the change here.

| ID | Convention | Since | Source |
|---|---|---|---|
| C-01 | Hypothesis seed 3145 for focused and full V3 runs; Hypothesis storage outside the repository. | 2026-10-14 | WC-archive slice checkpoints |
| C-03 | Evidence location for slices up to 2026-10-28: `testing/` at the repository root (recent C1 work) or `docs/v3/testing/` (earlier blocks). From 2026-10-28, C-06 applies. | 2026-10-14, amended 2026-10-28 | evidence directories |
| C-04 | Shared test builders live in `tests/v3/support/` or `conftest.py`; no cross-module import of private test helpers. | 2026-10-28 | developer decision (code review 2026-10-28) |
| C-05 | Mutation testing uses mutmut only, on changed decision/safety/authority functions; message-only survivors count as equivalent; hand-made mutants only for logic mutmut cannot reach, with a reason. Rule text in `DEVELOPMENT_POLICY.md`. Supersedes C-02 (see R-15). | 2026-10-28 | developer decision (code review 2026-10-28) |
| C-06 | Evidence is the commit message (tests, results, mutmut line, gates not run). A separate evidence file (≤ ~40 lines, in `testing/`) only for limitations, non-obvious equivalences, accepted risks or decisions for the developer. At 2026-10-28 there were 405 evidence files (≈2.6 MB). | 2026-10-28 | developer decision (code review 2026-10-28) |
| C-07 | `vulture` joins the V3 dev toolchain (hash-pinned in `requirements-v3-dev.in/txt`), scoped to `custom_components/heima/v3`, and feeds P-15. Its findings are reviewed, not gating. | 2026-10-28 | developer decision (code review 2026-10-28) |

## Rejected and superseded choices

Do not re-propose these without new evidence that meets the reopening condition.

| ID | Choice | Outcome and reason | Reopen only if | Date | Source |
|---|---|---|---|---|---|
| R-01 | Protobuf as the canonical/persistence codec | Rejected. Deterministic encoding is not canonical across schema/runtime changes, so fingerprints would still need a separate canonical rule; `Struct`/`Value` store numbers as double; generated messages are mutable. No benefit shown for the local Python/SQLite architecture. | A concrete external typed protocol needs it (as a wire format only, not canonical semantics). | 2026-10-14 | WC-archive "RFC 8785 versus other codecs" |
| R-02 | Switching to CBOR now | Not adopted; kept as an option (F-02). | Measured performance problems attributable to JCS. | 2026-10-14 | WC-archive "Codec direction…" |
| R-03 | Arbitrary-size integers, silent rounding, or converting large integers to strings | Rejected in favour of the safe-int domain (F-04). Precise decimals or large integers need a separately declared schema. | A spec change declares such a schema. | 2026-10-14 | `NUMERIC_DOMAIN_HANDOFF.md` |
| R-04 | Python `hash`/auto-generated dataclass equality as identity; sorting generic list contents during canonicalization | Rejected: equality/hash use canonical content; durable ids use SHA-256 of canonical bytes; list order is preserved (only declared sets such as `Location` room ids have their own order). | — | 2026-10-14 | WC-archive "Frozen payload / canonical serialization" |
| R-05 | Logging, I/O, HA events or diagnostic delivery inside value objects/builders | Rejected in favour of returned diagnostic descriptors delivered by the runtime (F-01). | — | 2026-10-14 | WC-archive "Fact construction API" |
| R-06 | `EvidenceInstant`-only module as the first implementation slice | Superseded by the shared payload/codec first slice. | — | 2026-10-14 | WC-archive "Earlier EvidenceInstant-first proposal" |
| R-07 | Intel/Rosetta virtualenv; global Homebrew Python update | Rejected (developer correction): native arm64 workspace-local runtime (P-03). | — | 2026-10-13 | WC-archive "Current task and approved decisions" |
| R-08 | Further mass-eviction optimization (chunked processing, concurrency, new structures); treating it as a gate before live HA wiring | Rejected/superseded by S-04. | Observed operational delays in HA or slower-hardware tests. | 2026-10-16 | WC-archive "Decision — defer further mass-eviction optimization" |
| R-09 | Hardware-specific timer rounding, grace periods, lateness discard or queue limits | Not chosen (P-09). | A developer decision based on measured hardware behavior. | 2026-10-14 | WC-archive "Hardware portability steering" |
| R-10 | Single-instant scheduler API (one reference instant for both job bases) | Rejected: wrong waits during a clock freeze; replaced by the paired reading (T-01, CA4-99). | — | 2026-10-14 | WC-archive "CA4-99 execution references applied" |
| R-11 | Generic weekly `CronEntry` lifecycle and `plan_weekly_job` | Removed: weekly cron is out of Initial V3 (T-02, CA4-101). | A spec reintroduces weekly cron. | 2026-10-15 | WC-archive "CA4-101 applied" |
| R-12 | Generic old-state fallback after overflow/restart | Not selected: re-seeding needs fresh producer assertions (S-05); desired-target checkpoints keep their own contract. | — | 2026-10-13 | WC-archive "Current task and approved decisions" |
| R-13 | Development order of `testing/V3_FULL_REVIEW_20261019.md` | Superseded by P-07 / `DEVELOPMENT_PLAN.md`. | — | 2026-10-19 | WC-archive "Checkpoint — corrected dependency plan" |
| R-14 | Placeholder/fictitious Layer 2–6 definitions or records to unblock composition, gap closure or inventory completeness | Rejected: only really staged and validated definitions count (`DEVELOPMENT_PLAN.md`, "Stato reale"). | — | 2026-10-19 | `DEVELOPMENT_PLAN.md` |
| R-15 | Hand-made targeted mutation scripts (`tests/v3/mutation_*.py` + `mutation_result.py`, former C-02) as the mutation technique | Superseded by C-05. mutmut was the approved tool (P-04) and was used until about 2026-10-20; the switch to scripts was never decided. By 2026-10-28 there were 197 scripts (≈18,700 lines). The author chose the mutants, so the evidence was weaker than generated mutants, and the scripts cost code and tokens. The drift came from the review cost of mutmut's message-text survivors; C-05 removes that cost by rule. | mutmut proves unable to run on a needed scope (environment or runtime), with measured evidence. | 2026-10-28 | developer decision (code review 2026-10-28) |
| R-16 | Former P-07 dependency order (A → B1 → C1–C3 → D1–D2, with all of Layer 3–6 staged in C2 before activation) | Superseded by P-16. Building each layer to completeness before its consumer existed left 139 of 266 modules reachable only from tests (2026-10-28). Layer 8 §11 shows that an activated composition with empty Layer 3–6 is valid. Original text: Dependency order: finish Layer 0/1 foundations (phase A), then the minimal real HA Layer-2 ingress (B1), then composed Layer 2–6 staging and activation (C1–C3), then end-to-end closure (D1–D2). `DEVELOPMENT_PLAN.md` is the plan; `testing/V3_FULL_REVIEW_20261019.md`'s order is superseded. | A spec change makes a non-empty Layer 3–6 composition mandatory before activation. | 2026-10-28 | developer decision (scope review 2026-10-28) |

### Superseded spec models still visible in the archive

The archive and old evidence records describe these models; they are no longer valid.
Follow the current planning spec.

| Superseded model | Replaced by |
|---|---|
| `reaction.decision` as an event claim with `snapshot_id` (CA4-79) | Per-Reaction state `reaction.decision.<digest>` (CA4-89/95) |
| CA4-86 response actor taxonomy | Verified `UserActor` and `user_response` kind (CA4-118) |
| Recovery checkpoint "critical entity allowlist" | Pushed `RecoveryObservationSet` (CA4-151/152) |
| `MappingInterpretation` `default=None` as a produced value | Rejected at staging; `NO_DEFAULT` means unavailable (CA4-154) |
| Empty `KeywordClassifier` as always-unavailable Calendar | Rejected at staging (CA4-157) |
| Opening `entity_id`, connection `access_type` | Removed; state via Sensor/Actuator opening refs (CA4-84/92/104) |
| One cooking heat-source anchor per room | Per-source `appliance.cooking_heat_source_active.<id>` (CA4-160) |
