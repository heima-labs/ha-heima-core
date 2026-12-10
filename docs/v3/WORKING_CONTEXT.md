# V3 implementation working context

Current state only. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `62b2a9f7`. Read the map, decisions and code/policy rules
once per phase or when changed; read `CA4_RECONCILIATION.md` only after planning
HEAD changes.

## Verified state — 2026-12-07

- Branch `feat/v3-implementation`. V3 is a clean implementation worktree,
  separate from V2 runtime and the planning specification worktree.
- I1–I6 and post-I7 D1 slices are recorded in their focused commits and evidence
  records under `testing/`. Do not infer V3 behavior from V2 or historical drafts.
- SUG-1: HA snapshot and on-demand Room/Zone/Person suggestions. SUG-2:
  Layer-2 discovery, Actuator and device-sibling prefill with one entity
  suggestion and deterministic ids. SUG-3: HA Store dismissal, restoration and
  stale-key reconciliation. FIX-ENV-1 full gate: 5,956 passed, one skip.
- PRQ-1: the guard binding schema has capability variants and an `ambient_dark`
  producer requirement; the panel matches nested capability pointers. The
  producer requirement suggestion key is registered, with no on-demand card yet.
- PRQ-2: the panel filters pending producer adds and stages the Sensor/Fusion
  creation flow for `ambient_dark`, then resumes the consumer draft. The
  ambient binding version and schema serializer each have one public source.
- PRQ-3: a guard consumer's `unknown_reference` staging error presents a
  `producer_requirement` card at the field; acceptance uses the creation flow,
  and dismissal rejects this source.
- GSW-1: group entities and `review_required` rows yield no entity suggestion;
  the Actuator form states live group/member overlap with active or pending
  Actuators. The switch and group purpose templates remain available.
- FIX-REF-1 (`36b58b1d`): simple reference choices retain null
  `choice_values`, so Actuator Location selection updates the form.
- FIX-UNIT-1: HA `unit_of_measurement` str subclasses become plain strings at
  the snapshot and read adapters. Regression tests failed before the fix and
  passed after it; full gate: 5,958 passed, one skipped.
- I8 N1 (`4c59c3c2`, fixes `6c03eebc`, `011bb1ab`): `system.health` reaches
  administrators through the outbox and the fallback `persistent_notification`;
  lab acceptance passed on 2026-12-02 (see previous slice).
- I8 N2: recipient-only Layer-6 generation, change-set edits, HA notify choices,
  object API and admin Notifications panel. CA4-227 staging/restart rules pass;
  isolated HA lab add passed.
- I8 P-RESTART: committed Person sources survive HA drift; bootstrap warns.
  Legacy archives migrate or invalidate an absent Person on code upgrade.
- I8 P-RESTART-FIX: removed the unreachable source guard, shared first-start
  builders, separated the empty Layer-6 archive case, and made CA4-187 orphan
  restart assertions independent of elapsed time.
- I8 P-RESTART-FIX-2: shared successor builders, removed the redundant bootstrap
  test, and checked every expected CA4-187 orphan terminal on restart.
- I8 N4b: failed notify calls retry at 30 s, 2 min and 10 min; fallback
  follows the last retry, and failed fallback retries every 30 min. Per-attempt
  recipients and reached ids, persisted-order retirement, memory commit and HA
  stop cancellation are implemented. Evidence: `testing/I8_N4B_MUTATION_LIMITS.md`.
- ONB-1: CA4-229 backend goal needs, `goals/list` and suggestion Room groups;
  S2, S14 and S18 covered. Evidence: `testing/ONB1_MUTATION_EVIDENCE.md`.
- ONB-1a: CA4-230 pending Reaction fields are read without query errors;
  candidate-composition remove and replace behavior is covered by S4–S6.
  Evidence: `testing/ONB1A_MUTATION_EVIDENCE.md`.
- ONB-2a: Reaction descriptors expose table-derived member channel pairs; the
  panel offers subject/intent-filtered Actuator channels and creation flows
  for member Actuators and trigger evidence Sensors. CA4-231 S1–S7 and
  CA4-229 S3/S4/S8 have Python or Node tests; lab rendering remains pending.
- ONB-2a-fix: device return is bound to the draft opened by the flow; offers
  read the current Reaction, unrelated navigation and drafts clear the flow,
  member show-all uses every paired picker, and need text waits for the current
  reply. Node regressions cover the confirmed defects.
- ONB-2b: Sensor Room groups offer environmental and evidence multiple selection;
  producer choices use pending remove/replace composition; generated-producer
  needs are bound to the Reaction draft id and Room. Node regressions cover all.
- ONB-2b-fix: evidence batch kind is editable; ids follow each row's kind and
  Room, missing decisions and staging errors render by row and field, and
  admission/vacancy choices come from the Sensor schema.
- ONB-3: goals are the second setup step, with per-visit Skip; Room goals open
  Reaction drafts and their device needs. Device suggestions group by Room,
  retain registered-device cross-listing and batch rules, and dismiss by key.
- DIAG-3b1a: live Layer 0 owner read ports and six diagnostics sections are
  implemented; no new recorded telemetry beyond hold operation id and queue budget.
- FIX-HOLD-AUDIT: failed lifecycle construction or claim admission keeps the
  cycle running and the hold effective, with a producer blocker and stream gap.
- DIAG-3b1b: the live sections now include discard, clock-gap/re-arm and
  observer delivery telemetry, plus exact last-transition hold discard status.
- FIX-CYCLE-CONTINUE-1: pending seed keys stay reserved across backlog cycles;
  one backlog dispatch path serves ordinary and overflow cycles.
- FIX-HISTORY-MAINT HM-2a: active cycles seal queue batches and signal one writer
  coordinator. HM-2a-fix makes settlement effects atomic under `_write_lock`,
  removes the admitted-step set, and fails authority closed after reload errors.
  HM-2a-fix-2 closes an interruption once per flush and preserves fail-closed
  authority across cancelled post-commit reloads and retries.
- FIX-HISTORY-MAINT HM-2b: one off-cycle retention job and alternating writer
  turns run time, count and watermark steps; footprint measurement is separate.
- FIX-HISTORY-MAINT HM-2b-fix: closed cycles cannot rearm retention; watermark
  crossing stays above until a false due report or zero-byte measurement.
- FIX-HISTORY-MAINT HM-3: indexed metadata discard and runtime maintenance
  share one `AtJob` and writer coordinator; CA4-235 S1–S8 are covered.
- DIAG-3b2: durable outbox, continuity and queue-loss sections read one SQLite
  snapshot with live hold-audit and unseeded-baseline state; CA4-232/233 pass.
- FIX-DIAG-3b2-1: continuity keeps durable values without an active cycle,
  live baseline loss supplies the unseeded start, and all six durable-read
  cursors close. No schema or other public contract changed.
- DIAG-4: administrator System offers a 24 h / 7 d diagnostics download,
  independent of Info. The panel saves compact builder JSON and retries query
  failures; the backend contract is unchanged.
- FIX-L0-DIAG-EMIT (CA4-236): closed `DegradationCode` set published from owner
  state; `clock_regression` producer diagnostic; per-kind write-outcome records
  in `PersistenceHealth`, shown in the continuity and outbox sections.
- FIX-PANEL-HOME (CA4-238): Zone/Opening edits, interior-only floor Zone suggestions,
  display-name labels, retryable goal errors and untranslated choice fallback.
- RH (CA4-237): one process-scoped resource snapshot producer drives the live
  retry-queue budget, `probe_stale` and the `runtime_health` diagnostics section.
- Preserve unrelated untracked `audit.json`, `audit_home.json` and
  `docs/assets/heima-avatar-kit/`; they are not part of I8 N1.
- Automatic DCO commits after a verified block are approved. Push, merge and
  deployment require separate authorization. No deployment occurred in D2.

## Current slice — RH (CA4-237, CA4-236 S11), complete (2026-12-10)

Base `72570277`, planning `62b2a9f7`. Changed HA setup, recurrence, active
cycle, probe and diagnostics; resource owner/publication ports and focused tests.
Full gate: 6,354 passed, one skipped; Ruff format/check, mypy, economy and diff
check passed. CA4-237 S1–S5/S7/S8 and CA4-236 S11 are covered; S6 is I9,
S14 awaits Layer 5. C-09 scanner: zero compound decisions. C-08 mutmut exempt:
health telemetry is not persistence, safety or authority logic. No open spec
question or approved implementation decision. Preserve unrelated untracked
audit/avatar files. Next: start I9 in a new chat after this commit.

Spec digest: L0 §9 refresh once at bootstrap and once per §4.4 60-second
continuity tick, off-loop, at most one in flight; an in-flight tick is a failed
refresh and is published without replay. Probe failure keeps the last reading;
unsupported fields are absent with capabilities unset, not a failure. `probe_stale`
is inactive before first publication, opens on failure and closes on success.
Each publication recomputes `max(32 MiB, 5% × enforceable limit)` (§4.6).
Cycles record one O(1) sample at meaningful intake/result commit. L0 §10 and
L8 §14.1 require latest snapshot, source, capabilities/freshness, field absence
and reasons, effective limits, latency distribution and last failure in diagnostics.
CA4-237 S6 is I9; CA4-236 S14 awaits the Layer-5 follow-up.

## Previous slice — FIX-L0-DIAG-EMIT (CA4-236), complete (2026-12-08)

Base `821ee448`, planning `9f48f028` (CA4-236 `bca2f035`, CA4-237 `9f48f028`).
Codex stopped at its usage limit; Claude rewrote the partial work. Changed
`contracts/runtime_health.py`, `runtime/persistence_health.py`,
`runtime/health_projection.py`, `runtime/retention_maintenance_owner.py`, HA
`active_cycle.py` and `diagnostics.py`, their tests, `pyproject.toml` (mutmut
`also_copy`), plan (block RH), reconciliation rows CA4-236/237. Full gate: 6,320
passed, one skipped; format/check, mypy, economy and diff check passed. CA4-236
covered except S11 (no probe refresh: plan block RH) and S14 (no Layer 5
follow-up producer). C-08 mutmut did not run: stats collection fails on
active-cycle integration tests inside `mutants/` (`testing/FIX_L0_DIAG_EMIT_MUTMUT.md`);
MC/DC rows cover the three compound decisions. No open spec question.
Next: developer chooses the next B0 item; RH (CA4-237) is planned before I9.

Spec digest: L0 §9 CA4-236: seven `DegradationCode`s, each open/closed only by
owner events; recovery, count ceiling and `clock_regression` are not codes. L0
§9 CA4-237: probe refresh at owner bootstrap and per §4.4 60 s tick, off-loop,
one in flight; in-flight at next tick = failed; publish after every refresh;
stale = `probe_stale`. L0 §10: per-kind write-outcome records. L3 §5.3: stale
snapshot gives `capacity_unknown`.

## Previous slice — DIAG-3b2, complete (2026-12-08)

Base `da5a5620`, planning `81ff874a`. Changed
`storage/read_durable_diagnostics.py`, HA `startup.py`, `diagnostics.py`,
`active_cycle.py`, runtime `active_cycle_execution.py`, storage/HA diagnostics
tests, plan, decisions and mutation evidence. One worker read supplies three durable sections;
live hold-audit and unseeded keys supply current incomplete streams. The plan
places §10 write failures in FIX-L0-DIAG-EMIT. Focused: 39 passed. Full gate:
6,285 passed, one skipped; Ruff format/check, mypy, economy, diff check and
CA4-232/233 coverage passed. C-08: storage 82 killed, two message-only survivors;
diagnostics 151 killed, eight message-only and one equivalent `setdefault`
survivor. No open spec question, schema change or deployment. Preserve unrelated
audit/avatar files. Next: DIAG-4 in a new session.

Spec digest: L0 §10: outbox kind/phase counts, oldest `ready` age and delivery
retries; continuity watermark, process interruption, per-stream availability;
retry queue losses and global epochs. L0 §4.4: failed hold audit blocks that
stream from the transition instant. L8 §14.1 CA4-232/233: person suffixes use
pseudonyms; non-windowed sections stay complete; mapping failure suppresses
private sections. Diagnostics run off-cycle. Write failures are deferred to
FIX-L0-DIAG-EMIT by developer decision 2026-12-08.

## Previous slice — FIX-HISTORY-MAINT HM-2a-fix-2, complete (2026-12-07)

Base `905242a5`, planning `81ff874a`. A multi-batch flush now calls interruption
closure once. Cancelled post-commit reloads mark authority dirty, complete
composition publication or governance revision/listeners, then propagate the
original cancellation. Retry success advances revision and listeners in its
writer lease. Full gate: 6,198 passed, one skipped; format/check, mypy,
economy and diff check passed. C-08: 83 killed and 37 survivors, with changed
control-flow survivors resolved by tests. No open spec question or schema
change. Evidence is in its signed commit.

## Relevant decisions and limits

- `PRQ_MICROTASKS.md` records the completed PRQ slices.
- `IMPLEMENTATION_DECISIONS.md` D-I6-1..5 own the frontend toolchain, Node
  tests, panel layout and earlier form scope. SUG-4 extends that scope for Zone.
- Layer specs in the planning worktree own product behavior; this file is a
  handoff, not a source of new specification decisions.
