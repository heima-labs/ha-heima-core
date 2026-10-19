# Preliminary V3 review — 2026-10-19

This is an earlier, incomplete checkpoint. Its claim below to cover the full
implementation and its dependency plan are superseded by the later critical
review shared with the developer on 2026-10-19. That review demonstrated an
Opening-name collision defect, an invalid mutation-kill classifier, and a
repository-wide formatting failure; it also reordered implementation to finish
Layer 0/1 before the complete Layer 2–6 composition. Do not use this document
as an acceptance report or as the current development order.

Implementation: `feat/v3-implementation` at `b064f60`, clean at review start.
Authority: planning `feat/v3-planning` at `9b93c16`, clean. Read its registry,
workflow and owning Layer 0/1/2 contracts. This review covers the full V3
source tree, tests and HA bootstrap, not only the latest commits. Severity
describes the consequence if the present pieces were treated as an operating
integration; an explicitly incomplete candidate is not itself an activation bug.

## Demonstrated defects

No critical defect in an *implemented and claimed active* contract was
demonstrated by this review. The runtime currently opens the process gap and
does not advertise a valid active generation or complete historical coverage.
That conservative behavior is essential. The items below are missing contract
paths or risks; they must not be relabeled as passing end-to-end behavior.

## Missing contract paths

| Severity | Evidence and concrete scenario | Required behavior |
| --- | --- | --- |
| P0 | `custom_components/heima/__init__.py:23-44` and `v3/adapters/ha/startup.py:70-111`: real HA starts a SQLite worker, opens a gap and reads an `UnvalidatedComposition`; no active layer pointers or cycle runner follow. An administrator cannot operate a Sensor or produce a committed cycle in this integration. | Layer 0 §4.1/§4.7, Layer 2 §2.5: fully staged durable composition, atomic cycle-bound activation and producer evaluation. |
| P0 | `v3/storage/read_composed_generation.py:107-138` checks stored shape, but no caller semantically rebuilds Layer 2–6. `v3/storage/sqlite_composed_generation.py:68-80` explicitly delegates staging, actor, impact and clock proof to a future caller. A structurally valid but semantically invalid candidate could only be rejected by that missing caller; SQL alone cannot authorize it. | Layer 0 §4.7: all layers, dependency impact, authenticated actor, confirmed fingerprint, durable transaction, then pointer swap. |
| P0 | `v3/runtime/active_intake.py:10-58` accepts caller-provided inventory, read and health ports and detects only a visible pointer change. No active-generation owner or real HA composition supplies these ports. A caller could make all three return self-consistent invented results. | Layer 0 §4.4/§4.6: fresh complete intake of every *active* binding, valid source health and a cycle-held generation before closure. |
| P0 | `v3/adapters/ha/startup.py:39-68` exposes no producer admission/drain, close or historical-read path; root HA stop only closes the worker. After a hard crash or ordinary stop the process interruption stays open, as expected, so no complete historical read is available. | Layer 0 §4.4: durable fresh-intake closure, all accepted fact/audit accounting, orderly stop and complete coverage assessment. |
| P1 | `v3/runtime/sensor_staging.py:157-217` accepts candidate `zone_ids` and opening references, not authenticated staged Zone/Topology. No Fusion, Actuator, formula or Layer 3–6 validator is composed. A candidate referring to a declared opening can pass even though no actual Topology generation exists. | Layer 1 §§6–7; Layer 2 §2.5: exact spatial and cross-layer resolution before activation. |
| P1 | `v3/runtime/sensor_staging.py:106-123` validates age and bounds shape; `v3/adapters/ha/binding_reader.py:68-108` reads raw availability. No cycle path checks `last_reported`, numeric bounds, source-shape drift or emits a `HouseFact` with confidence and provenance. A stale in-range-looking HA value is only decoded, never certified as a valid Sensor fact. | Layer 2 §§3.2–3.3: report-age and inclusive canonical-unit bounds gates, diagnostics, source provenance and fresh facts. |
| P1 | `v3/storage/startup_interruption_gate.py:160-211` contains process coverage only; no composed reader merges process, clock, queue, required-stream gaps, records and retention. A request spanning ordinary overflow cannot be answered as complete/incomplete by one authoritative reader. | Layer 0 §§4.3–4.4: all required coverage scopes and retained records in one read. |

## Risks requiring targeted verification

| Severity | Evidence and scenario | Gate |
| --- | --- | --- |
| P1 | `v3/runtime/fact_retry_queue.py:168-245` and `v3/storage/writer_host.py:98-224` have local ownership/settlement tests, but no HA producer drives the queue while SQLite stalls. The actual event-loop latency and irreducible-overflow path under live load are unmeasured. | Layer 0 §4.6: bounded, nonblocking admission and complete loss accounting; inject a held writer in the isolated HA lab. |
| P1 | `v3/storage/sqlite_transactions.py` and process/queue SQL have unit transaction tests, but no process-kill matrix around live fact append, closure, stop and restart. A green in-process rollback test cannot establish recovery after uncertain COMMIT. | Layer 0 §§4.4/4.6: restart must reopen conservatively and replay idempotently; kill at before/during/after COMMIT points. |
| P2 | `tests/v3/live_ha/probe_component` verifies HA State objects and unit drift only. Most tests instantiate fake ports or SQLite in memory; `testing/` mutation reports cover focused slices, not an integrated activation/intake/persistence path. | Layer 0/1 and Layer 2 acceptance: a manifest-backed end-to-end scenario with actual HA State objects, restart and historical read. |

The Room and Sensor values are explicitly candidates. `v3/storage/sqlite_composed_generation.py`
does not create a manifest at schema initialization. The last recorded isolated HA
probe found zero manifests and an open process gap; this review did not repeat a
live database query and treats that observation as historical evidence only.

## Dependency-ordered development plan

| Step | Why / verifiable result | Acceptance and necessary tests | Unlocks |
| --- | --- | --- | --- |
| 1. Stage Zone and Topology against Room | Replace unauthenticated spatial declaration inputs with immutable candidate records. | Layer 1 membership, role, opening and derived graph rules; decision table, boundaries, MC/DC, properties and mutants. | Exact Sensor spatial references. |
| 2. Complete Layer 2 RegistryGeneration | Stage Sensor age/bounds/source shape, Fusion DAG, formulas and Actuator channels together. | Reject every invalid source, claim, reference, unit and cycle; tests against representative HA State objects. | Validated Layer 2 candidate and semantic fingerprints. |
| 3. Stage Layers 3–6 and cross-layer impact | Every manifest ref must correspond to a fully validated candidate. | Breaking/semantic/unaffected dependency cases, actor/confirmation/base CAS, rollback, property and mutation tests. | A valid composed-generation write. |
| 4. Activate a real composition | Bind SQL receipt and cycle-clock instant to one atomic active pointer. | Crash/replay around COMMIT, no mixed generation across cycles, restart rebuild of all five layer records; isolated HA live activation. | Authoritative active inventory and cycle lease. |
| 5. Wire Layer 0/1 cycle and fresh HA intake | Turn active Sensor readings into facts and complete accepted-work inventory. | Real HA state/attribute/calendar reads, source health, generation fence, absence and stale-value cases, fact/marker atomic write. | Trusted fresh-intake proof. |
| 6. Close process/global gaps and drain | Bind the full intake and producer accounting to existing SQL gates. | Held-writer overflow, uncertain commit replay, kill/restart matrix, orderly stop only after all-written proof. | Durable continuity boundary. |
| 7. Compose historical reader | One assessment across process, clock, queue, stream availability, records and retention. | Request clipping and boundary matrix, retained/truncated records, restart and isolated HA end-to-end query. | Layer 0/1 complete-coverage acceptance. |

The first meaningful milestone is steps 1–5: a **valid five-layer composed
generation**, cycle-held active Layer 2 inventory, real HA facts and atomic cycle
commit. Steps 6–7 complete the Layer 0/1 continuity and historical-read claim.
Do not close the process gap or claim that milestone from a synthetic manifest.
