# Prompt to resume V3 implementation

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

Use this prompt when starting a new chat in the V3 implementation worktree. It is also a checklist after context compaction; the repository files, not the chat summary, carry the durable state.

> We are implementing Heima V3 in the `ha-heima-component-v3-implementation` worktree on `feat/v3-implementation`. First confirm this is the current working directory; if another tree is open, navigate to this worktree before editing. Read root `AGENTS.md`, `docs/v3/WORKING_CONTEXT.md`, `docs/v3/CODE_RULES.md`, and `docs/v3/DEVELOPMENT_POLICY.md`. Check `git status`, branch and recent commits; reconcile any difference from the context file, including uncommitted instruction changes. For the current task, check Git status and HEAD in the adjacent `ha-heima-component-v3-planning` worktree, then read the authoritative layer specification and its contract dependencies there (Layer 0–6 and Layer 8 are currently authoritative), starting with its `AGENTS.md`, contract registry and spec workflow. That worktree's committed specs are currently newer than this code checkout's copies. Identify approved requirements, current issue status, and implementation decisions separately. Continue the recorded next action, or follow my newer instruction. Work in a bounded slice, use the approved five-method testing rule, and update `WORKING_CONTEXT.md` before stopping with exact files, evidence, risks and next step. Do not infer implementation or test completion from a specification's DONE status. Git and deployment sections are proposals pending developer review; do not treat them as approved. Do not deploy or merge without the required authorization.

If the user gives a new objective, that instruction takes precedence over the recorded next action. If the context file is stale, repair it from Git and the actual files. Never let this prompt override current user instructions or the authoritative V3 layer contracts.

## Layer 0/1 synchronization checkpoint

At planning `c8a68a8`, the Claude handoff for CA4-71/72/73/74/75/78/79/80 was
checked against the owning specs. Read the eight-item mapping in WORKING_CONTEXT
before continuing the fact-model discussion. HouseFact still has exactly five fields.
Notification event values contain notification_key, severity, context_version and
closed context, never title/message; audit events such as reaction.decision use their
own typed values. Observer deliveries are transient runtime records; generations are
configuration records retained indefinitely. Neither belongs inside HouseFact.
The generic module/API proposal and first EvidenceInstant slice remain unapproved.
For this synchronization, the developer required no planning-worktree edits: report
any exact contradiction/gap for their decision. Recheck current planning HEAD/status
and owning text on resumption; this checkpoint does not freeze the specs.

## Current implementation decisions

The user approved immutable dataclasses, one public `build_house_fact` construction
entry point and `FactBuildResult(fact, diagnostics)`; runtime delivers returned
diagnostics. Essential invalid content rejects construction, invalid evidence is
dropped with a diagnostic. The shared payload/codec first slice was subsequently approved and implemented;
full HouseFact assembly and later contracts remain to discuss. RFC 8785 is retained; CBOR is an alternative to evaluate if measured
performance problems justify it, not an automatic switch. Numeric domain is approved: non-boolean integers in ±(2**53-1), finite binary64
floats and no implicit numeric conversions. Owning-spec alignment is complete via CA4-96 (`15ccdcd`); rfc8785 0.1.4 was
subsequently approved and implemented in the first payload slice. Read NUMERIC_DOMAIN_HANDOFF.md. At planning `f52f86f`, Layer 0 §§7.4.1/9 add read-only
recovery occurrence and health/diagnostic handoffs to Layer 8 §10.3 projections,
without changing mechanisms or HouseFact fields; account for this consumer during
runtime design.

## Addendum checkpoint — planning `20bc9ae`

Read the six-item mapping in WORKING_CONTEXT for CA4-83/84/85 and the confirmed
CA4-82/80/79 rules. Room is owned by Layer 2 §2.6; Location keeps opaque references.
Opening has display_name metadata; ResolvedConnection has no access_type and is
derived from passable openings. Layer-5 catalog renames create a new layer generation
with the same Reaction configuration generation and no operational invalidation.
Display-name trim/NFC/case-fold collision checks never normalize stable identifiers.
Layer 8 is authoritative since `5f4cf1b`. The numeric domain was subsequently approved on 2026-10-13; coordinated
specification clarification was completed by Claude in `15ccdcd` (CA4-96). Do not edit planning here.

## Latest Layer 0/1 sync — 2026-10-14, planning `793b6a2`

This supersedes older checkpoints: reaction.decision.<digest> is now a per-Reaction
STATE, not an event (CA4-89); ReactionDecisionValue has no snapshot_id and includes
not_triggered/normal_exit. Removal/invalidation writes unavailable (CA4-95). Opening
has closed type/orientation vocabularies and no entity_id (CA4-92). Apply common
Layer-2 §2.7 name length/scoped uniqueness rules (CA4-91). Response ingress accepts
verified admin/resident and assigns matching source kinds; actor_ref stays governance
only. Accepted learned proposals commit through the composed atomic transaction
including review transition. Read the latest mapping in WORKING_CONTEXT.
At that checkpoint the numeric domain was not yet incorporated. The subsequent
CA4-96 update below resolves this pending alignment.

## Latest numeric-domain sync — 2026-10-14, `15ccdcd`

CA4-96 incorporates the approved numeric domain in Layer 1 §§3/4/4.3/10, with
references from Layer 0 §4.1 and Layer 5 §6.0 facet codec. Verification found no
discrepancy with NUMERIC_DOMAIN_HANDOFF.md. Structural checker: 96 CA4 issues, none
open, 128 contracts/72 reviews; no runtime tests. Numeric spec alignment is complete;
do not request it again. The subsequent first-slice entry below records the approved serializer and
implemented frozen-payload behavior; discuss the next contract after its review.

## First implementation slice — completed locally

The user approved rfc8785 0.1.4, private map/tuple deep freezing and the shared
payload/codec first slice, requested an instruction commit then implementation.
Instruction commit: `7ca1700`. The first behavioral slice now has canonical_json.py,
payloads.py, separate hashed runtime lock, tests, mutmut config and test evidence
in testing/PAYLOAD_CONTRACT.md. 109 tests pass; 265 mutants, 231 killed, 34 reviewed
as equivalent to the runtime contract, plus six killed module/decorator mutants.
No HouseFact assembly, HA adapter, storage or deploy exists yet. Changes from this
slice are not committed; inspect Git before continuing. Discuss the next contract
rather than resuming the old serializer-selection or numeric-pending proposals.

## Layer-0 temporal foundation — latest implementation scope

The user authorized proceeding with Layer 0. instants.py and timing.py implement
strict canonical time/duration/civil-field validation plus immutable Window, AtJob,
recurrence/CronEntry and CalendarWindow definitions. 201 tests total pass, 92 new;
188 timing mutants, 110 killed, 78 reviewed as contract-equivalent, seven targeted
module/decorator mutants killed. Read testing/TIMING_CONTRACT.md. Scheduler dispatch,
cycle clock, weekly next-due/DST execution and calendar cache are still pending.
This supersedes the earlier next action to ask whether to continue implementation.
All implementation changes remain uncommitted; preserve them. No spec edits/deploy.


## Critical review checkpoint — 2026-10-14

The implemented payload/codec and temporal foundation were reviewed against planning
9cd077e (clean). Fixed missing independent duration validation at IntervalRecurrence
admission (Layer 0 §3.1); see TIMING_CONTRACT.md for failing-before-fix and five-method
evidence. Current suite: 216 passed; 10 supplementary timing mutations killed;
Ruff/type/format pass. Earlier mutmut counts describe the preceding revisions.
All implementation/review changes remain uncommitted. Next work remains the
injected-clock monotonic scheduler; no HA runtime/storage completion is implied.


## Latest checkpoint — AtJob dispatcher

Payload/temporal/review block committed as e3e4314 at the user's request. The new
runtime/timing.py dispatcher and tests are local, uncommitted: 241 total tests pass;
95 new-scope mutants, 87 killed, 8 generic-error-prose survivors reviewed. Read
WORKING_CONTEXT and testing/ATJOB_DISPATCH.md. The injected monotonic timer port
has no concrete adapter yet. Cycle clock/discontinuities, diagnostic emission and
recurring next-due/DST execution remain pending; next action is Layer 0 §3.5.
Earlier uncommitted notes and scheduler-next notes are historical.


## Hardware portability steering

AtJobs must work correctly from Raspberry Pi to desktop hardware. Latest suite is
245 passing with simulated delayed callbacks and equal-deadline bursts; no actual
ARM/HA benchmark has run. Read WORKING_CONTEXT and ATJOB_DISPATCH.md: asyncio may
wake early by a clock-resolution, so the concrete timer adapter needs monotonic
minimum-deadline protection. Prioritize this adapter verification before the cycle
clock. No hardware-specific minimum, lateness/grace policy or device matrix was
approved. Pending dispatcher/test/docs changes remain uncommitted.


## Latest checkpoint — guarded asyncio timer

Dispatcher + delayed-callback tests committed as be83856. New asyncio monotonic
adapter/tests/evidence remain local and uncommitted. It guards early wakeups, avoids
busy waiting and preserves tiny positive delays at large uptimes. Read WORKING_CONTEXT
and MONOTONIC_ADAPTER.md: 286 tests pass including two real asyncio-loop cases;
117 scoped mutants, 92 killed, 25 contract-equivalent survivors reviewed. No HA/ARM
benchmark or lifecycle wiring exists yet. Next step returns to Layer 0 §3.5 cycle
clock/discontinuities; earlier adapter-pending notes are historical.


## Latest checkpoint — cycle clock/classification

Guarded asyncio timer block committed as beaac58. New runtime/clock.py/tests/evidence
are uncommitted: 319 tests pass, 125 scoped mutants (112 killed, 13 reviewed equivalent),
three supplementary mutations killed. Read WORKING_CONTEXT and CYCLE_CLOCK.md.
A backward adjustment can occur without any frozen cycle: -2 s correction between
60 s readings still advances wall 58 s. The §3.5 gap-start rule needs clarification;
see clarifications/CLOCK_GAP_BOUNDARIES.md. The user approved preparing this note for Claude; it is ready to hand off. No gap/diagnostic policy was invented or spec edited.
Independent next work: recurrence next-due/DST (§3.1); dependent gap wiring awaits
clarification. No HA clock adapter/engine integration/ARM benchmark yet.


## Latest checkpoint — CA4-98 resolved and applied

Planning dd89383 verified clean. The clock-gap ambiguity is resolved; the original
clarification note now records CA4-98. runtime/clock.py returns diagnostic/re-arm
requirements, detection point, corrected previous+1us floor position and immutable
gap intents with finish(tick). See current CYCLE_CLOCK.md: 336 tests pass; 198 mutants,
185 killed, 13 equivalent survivors reviewed; four supplemental mutants killed.
All clock changes remain uncommitted, latest commit beaac58. Persistence/emission/
periodic/re-arm wiring is still pending; computing end does not acknowledge a gap.
Next independent slice: internal recurrence next-due/DST (§3.1). Earlier clarification
pending notes are historical and no longer block this policy.


## Latest checkpoint — critical clock review

Fixed forward-jump gap bounds while cycle instants remain frozen; regression tests
failed first. Current suite 338 passes, fresh mutation 202 total/189 killed/13 reviewed
equivalent survivors, four supplements killed. Clock/review changes are uncommitted.
New separate clarification: §3.1's cycle-instant scheduling reference conflicts with
corrected-wall deadlines while §3.5 floors cycle time. Read
clarifications/CLOCK_SCHEDULING_REFERENCE.md before integrating those services.
CA4-98 remains resolved; no spec/scheduler-reference policy was silently changed.


## Latest checkpoint — CA4-99 applied

Planning d58431c verified clean. Scheduling-reference contradiction resolved: scheduler
now requires ExecutionClockReading(wall,cycle_instant); wall_clock uses raw wall,
elapsed uses floored cycle clock. CycleClock supplies captured pairs at cycle/periodic
comparison and read_execution between cycles without consuming state. Single-instant
API rejected, all local consumers migrated. Read CA499_EXECUTION_REFERENCES.md:
355 tests pass, 330 scoped mutants/301 killed/29 reviewed equivalent survivors,
five supplements killed. All clock-related changes remain uncommitted; last commit
beaac58. Actual HA/persistence/periodic/automatic re-arm wiring and ARM benchmarks are
still pending. Next independent slice: internal recurrence next-due/DST, choosing
reference by basis. Earlier ambiguity/API/evidence notes are historical.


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

## Latest next action — overflow admission decision

The pure overflow decision is implemented and committed with the latest checkpoint.
Read WORKING_CONTEXT's final section and testing/OVERFLOW_ADMISSION.md plus the
mutant review. Next: version-fenced application to the live queue, including
in-flight lifetime/accounting and stale writer receipts. Do not expose a discard
API or wire admission before that complete path is defined and verified. Durable
bindings, per-key recovery, closure, SQL and HA wiring remain pending. Commit every
completed verified block automatically; push/merge/deploy require separate authority.

## Latest next action — pending snapshot fences

Read the last WORKING_CONTEXT checkpoint and PENDING_FENCES evidence. Pending queue
snapshots now have revision identity checks. Next: joint ownership with stream/
global markers and safe in-flight payload lifetime/accounting, before any discard
API. No live overflow, SQL or recovery integration yet. Post-commit critical review of `4bb9480` completed with no defect found; see
PENDING_FENCES_REVIEW.md for evidence and remaining integration limits. Automatic verified commits remain approved;
push/merge/deploy separate.

## Latest next action — fact retry queue ownership

Read the last WORKING_CONTEXT checkpoint. FactRetryQueue now applies complete
fact-only overflow with marker ownership and reconciles the one active writer
attempt without reviving discarded data or clearing newer marker versions. Its
acknowledgement is trusted host bookkeeping, never baseline/closure proof. Next:
full per-cycle SQL, stream refs and continuity/audit ownership, host diagnostics
and dispatch, then validity/recovery, before live integration. Account separately
for detached payloads still held by a worker. Do not create another fact journal.
Current planning dirty CA4-109 adds L0 health occurrences; no queue rule changed.
Commit each verified block; push/merge/deploy require separate authorization.

## Latest next action — CA4-109 stopped at specification review

Implementation HEAD 7c77c49 unchanged. Planning e170995 read-only, clean. Read
clarifications/RUNTIME_HEALTH_CA4109.md: exact persistence-failure recovery criterion
is missing, and the operation_id formula aliases distinct returning cause changes
in one episode. Both need Claude's normative clarification before health code.
Review/handoff docs uncommitted, following supplied no-commit instruction. Resource
telemetry is not runtime error; activation is not implemented. Only formula
reproducer ran; no new full suite/mutation/gates. Prior 1988-test baseline stands.

## Latest next action — runtime health CA4-110 implemented

Read final WORKING_CONTEXT and RUNTIME_HEALTH evidence. Both CA4-109 blockers are
resolved by planning 907fdf2. Health contract/tracker and persistence owner exist,
but no SQL host, activation, Layer6/8 delivery or HA wiring. Future host supplies
ordered actual-write outcomes/retained-work releases and explicit manifest state;
observe only outside cycles, retry original immutable occurrence. Continue the
full-cycle persistence/continuity/audit host work. Commit each verified block under
the standing developer instruction; push/deploy/merge still need separate authority.

## Latest next action — atomic cycle fact SQL

Read final WORKING_CONTEXT and SQLITE_CYCLE_BATCH evidence. Facts plus cycle marker
can commit atomically; exact replay is explicit no-op. No source/HA dispatcher or
full-cycle sealing owner yet. Next compose accepted facts/audits/continuity/loss
metadata under a genuine full end-of-cycle boundary and implement remaining latest
index/validity/ref mapping before live wiring. Treat result as a candidate until
writer.run returns; classify health outcomes at host level, never in SQL. Do not
infer complete history/recovered baseline/clean shutdown from a cycle marker.
Commit each verified block per standing developer instruction.

## Latest next action — full-cycle append sealing

Read the final WORKING_CONTEXT and CYCLE_SEAL evidence. The existing coordinator
now freezes intake once, seals its final append ordinal and prevents late mutation.
Loss-free SQL composition verifies complete ordinal coverage with original refs.
No full audit/continuity inventory, loss-proof composition, source-ref mapping,
latest-value validity or writer host/HA wiring yet. Pair this fact boundary with
complete independent durability accounting; do not relabel an ordinal as a global
sequence or a durable/fresh-HA proof. Preserve no-payload-journal design and automatic
verified commits; push/deploy/merge remain separate.

## Latest next action — matched accounting inventory, 2026-10-16

Read the final WORKING_CONTEXT checkpoint and testing/LAYER01_REVIEW_ACCOUNTING.md.
The critical review of committed Layer 0/1 paths found no new confirmed defect.
The compact process-local inventory now binds fact/audit/continuity/loss obligation
IDs to exact writer settlement and projects mixed matched resolutions as accounted
ranges without retaining every successful item. It does not issue full-producer,
SQL-truth, HA-intake, loss-boundary or recovery proof. Next compose actual
idempotent SQL obligations and durable source-ref/loss/invalidation metadata,
then integrate watermark-owner settlement and prefix retirement before live HA
wiring. Preserve automatic verified commits; push/merge/deploy remain separate.

## Latest next action — CA4-118–126 alignment, 2026-10-19

Read the final WORKING_CONTEXT checkpoint, `DEVELOPMENT_PLAN.md`,
`testing/PEOPLE_MODEL_ALIGNMENT.md` and
`reviews/PEOPLE_MODEL_SPEC_REVIEW_20261019.md`. Planning was clean/read-only
at `bea1204`; its structural checker passed (8 layers, 149 contracts, 126
issues, 102 reviews). Existing source contracts, manual-control claim,
occupancy evidence scopes and calendar-domain staging are aligned; 2,707 V3
tests, Ruff lint/format, mypy, diff check and selected mutation suites passed.
No new Person/household/policy subsystem or live HA test exists. Six ranked
spec findings need developer decisions before dependent people-model producers.
Next code step is A2: write an in-flight overflow regression, then compose
matched queue-loss and baseline-validity SQL obligations without closing the
process gap or claiming a complete active producer inventory. Commit each
completed verified block; no push, merge or deployment.

## Latest next action — A2 queue-attempt composition, 2026-10-19

Read final WORKING_CONTEXT, `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md` and the
A1/A2 plan. Planning was clean/read-only at `bea1204`. A captured queue
attempt now has one atomic SQLite compositor for bindings, stream/global loss,
cycle facts/marker and baseline seeds. Eight focused and 2,715 full tests,
Ruff, mypy, diff and four selected mutations passed. It is not yet connected
to complete A1 accounting or a matched queue-ack owner. The multi-cycle lease
and uncertain older-write regression now passes: 2,723 V3 tests, Ruff, mypy,
diff and 13+8 selected mutations. The follow-up SQLite transaction re-probes
the original cycle as exact or absent; the absent branch requires loss coverage
and an empty cycle marker. Next: an owner that durably declares the loss and
resolves the original obligation through exact writer settlement. Do not grant
active producer, complete-intake,
watermark or gap-closure proof. Commit each verified block; no push/merge/deploy.

## Latest next action — A2 pre-dispatch overflow owner, 2026-10-19

`OverflowCycleOwner` now registers and settles original fact/loss/continuity
obligations for one completed cycle with overflow before dispatch. It rejects
independent audit, no-loss use and external completeness claims. Six focused
and 2,729 full V3 tests, Ruff, mypy, diff and six selected mutants passed;
see `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. Planning remains `bea1204`.
Next: a wider owner for multiple completed cycles and an in-flight eviction
after an uncertain old write, using the atomic prior-cycle probe to choose
written versus loss-declared membership. Keep active producer, audit, intake,
watermark and gap-closure proof open. Commit each verified block; no push,
merge or deployment.

The owner also has a post-COMMIT lost-receipt regression: an uncertain host
result retains obligations and queue work; exact no-op replay settles them.
Seven focused and 2,730 full tests pass. This does not yet cover an eviction
that occurs while the older uncertain writer is in flight.

## Latest next action — A2 in-flight eviction settlement, 2026-10-19

`InFlightEvictionOwner` now handles two completed fact-only cycles when the
newer admission evicts every original fact of an uncertain older write. It
probes exact versus absent durability, rechecks inside the follow-up SQL
transaction and settles original fact/loss/marker obligations from the matched
receipt. Seven focused and 2,737 full tests, Ruff, mypy, diff and seven selected
mutants passed; see `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next:
generalize the coordinator to partially retained old batches, further cycles,
global loss and follow-up uncertain retry; then compose baseline, audit and
continuity obligations without false active-producer authority. Planning
remains clean at `bea1204`; commit each verified block, no push/merge/deploy.

## Latest next action — A2 uncertain follow-up recovery, 2026-10-19

The two-cycle owner now probes an uncertain stream-loss follow-up batch for complete absence or exact durability. Absent replays under the original old-cycle guard; exact is rechecked in the final accounting callback before queue acknowledgement. The new before/after-COMMIT regressions and direct missing-loss probe pass; full V3: 2,740 tests; mypy: 79 files; 19 selected mutants killed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Continue A2 with partial old eviction and global loss, then broader cycle/baseline/audit ownership. Planning remains read-only at `bea1204`; commit each verified block, no push/merge/deploy.

## Latest next action — A2 partial old-cycle eviction, 2026-10-20

The two-cycle owner now reconciles a partially evicted old batch after a failed receipt: absent durability writes retained old references in the original cycle with stream loss for discarded originals; exact durability proves the full original and skips rewriting its subset. Six old/follow-up SQLite combinations, a direct compositor probe, 2,747 full V3 tests, mypy on 79 sources, Ruff and 21 selected mutants pass. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Continue A2 with global overflow, wider cycles, baseline/audit composition and bounded metadata. Active producer/coverage authority remains open. Planning is read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 in-flight global loss, 2026-10-20

The two-cycle owner now composes a stable caller-assigned global epoch id, verifies global loss coverage for discarded old/next facts and probes the exact persisted epoch during uncertain follow-up recovery. Four real SQLite old/follow-up COMMIT combinations and a conflicting-epoch probe pass; full V3: 2,752 tests, mypy on 79 sources, Ruff and 24 selected mutants pass. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Continue A2 with broader cycle ownership, baseline/audit composition and bounded metadata. Planning remains read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 inline audit event accounting, 2026-10-20

`OverflowCycleOwner` now registers explicit event audits at their append positions and settles their written/loss-declared outcome with fact, loss and cycle-marker SQL. A state fact cannot masquerade as audit. Real SQLite tests, 2,754 full V3 tests, mypy on 79 sources, Ruff and eight selected owner mutants pass. See `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. Continue A2 with broader cycle ownership, baseline validity and independent audit completeness. This block does not prove active producer authority or complete admission. Planning remains read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 baseline seed receipt probe, 2026-10-20

The queue-batch probe now verifies seed references and the current global invalidation along with exact cycle rows after an uncertain receipt. A batch rejects duplicate seeds for one state key. Real SQLite tests cover absent/exact, missing seed and stale invalidation; full V3: 2,756 passed, mypy on 79 sources, Ruff and 15 selected queue mutants passed. See `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. Continue A2 with wider cycle ownership, baseline admission/accounting and independent audit completeness; do not infer fresh-source or coverage authority. Planning is read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 multiple in-flight backlog cycles, 2026-10-20

`InFlightEvictionOwner` now composes several sealed cycles behind its first active write, preserving each cycle marker and original obligation. Three- and five-cycle real SQLite tests cover pre-COMMIT follow-up failure and post-COMMIT lost receipt; full V3: 2,760 passed, mypy on 79 sources, Ruff and 15 selected owner mutants passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Continue A2 with admission during an uncertain follow-up, subsequent retry chains, baseline admission/accounting, independent audits and bounded metadata. This narrow owner refuses admission after a follow-up attempt until reconciliation and has no live intake/coverage authority. Planning remains read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 committed predecessor in later lease, 2026-10-20

The user approved completing A2 to the Layer 0 specification. `QueueAttemptBatchWrite.committed_prior` now proves an exact prior batch inside a later SQLite transaction, allowing its retained refs in the later lease without writing them again. Direct real SQLite exact/absent and generated membership tests pass; full V3: 2,763 passed, mypy 79 sources, Ruff and 16 selected queue mutants passed. See `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. Next: owner regression for admission through an uncertain follow-up, then separate attempted and new cohorts; settle exact or absent old receipts without clearing newer loss. Bounded pending inventory metadata, independent audits, baseline admission and long retry chains remain. No live HA/coverage authority claim. Planning remains read-only at `bea1204`; commit every verified block, no push/merge/deploy.

## Latest next action — A2 active/uncertain follow-up admission, 2026-10-20

`InFlightEvictionOwner` now admits a later fact-only cycle during an active follow-up worker or after its failed/uncertain receipt. It freezes attempted counts and uses an atomic predecessor proof for exact prior durability, or recomposes after complete absence. A matched successful receipt with later admission settles only its own membership. Real SQLite 3/5-cycle scenarios, full V3 2,775 passed, mypy 79 sources, Ruff and 16 selected owner mutants passed. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next: reuse after clean success, no-overflow late admission, bounded pending metadata, independent audits, baseline admission and arbitrary retry chains. No active producer/coverage authority claim. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 cycle-only receipt probe, 2026-10-20

The batch probe now supports no-loss/no-seed cycle fact/marker writes: absent, exact and partial states are distinguished; `committed_prior` accepts a loss-free predecessor. Direct SQLite tests and 2,777 full V3 tests pass (seed 3145); mypy 79 sources, Ruff and 17 selected queue mutants pass. See `testing/A2_QUEUE_ATTEMPT_COMPOSITION.md`. Next: make the owner reusable after clean success, cover late loss-free cycles and ordinary uncertain receipts, then bounded pending accounting and audit/baseline ownership. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 reusable ordinary cycle owner, 2026-10-20

The owner now accepts further loss-free cycles after a clean success, recovers a lost ordinary receipt, and proves a prior loss without demanding its already acknowledged marker in the queue when a new no-loss cycle arrived during the older write. Real SQLite tests, 2,780 full V3 tests (seed 3145), mypy 79 sources, Ruff and 18 selected owner mutants pass. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next: bounded unresolved accounting under prolonged outage, independent audit inventory and baseline admission/settlement. No A1 producer/coverage authority. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 in-flight audit event accounting, 2026-10-20

The owner now explicitly registers `audit` obligations for event facts in first and later cycles, resolves evicted audits only with durable loss, and rejects a state fact claiming audit. Real SQLite and generated append-count tests pass; full V3 2,785 passed (seed 3145), mypy 79 sources, Ruff and 20 selected owner mutants pass. See `testing/A2_INFLIGHT_EVICTION_SETTLEMENT.md`. Next: bounded pending inventory and continuity-boundary retention during long outage, then baseline admission/settlement. Audit producer construction and A1 completeness remain separate. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 baseline seed in one overflow cycle, 2026-10-20

`OverflowCycleOwner` now attaches a caller-validated seed to its exact retained state fact and global invalidation, drops a seed whose fact is evicted or invalidation advances, and commits remaining seeds atomically with loss/fact/cycle. Real SQLite and generated seed-size tests pass; full V3 2,789 passed (seed 3145), mypy 79 sources, Ruff and 11 selected owner mutants pass. See `testing/A2_OVERFLOW_CYCLE_SETTLEMENT.md`. This is storage mechanism, not producer freshness authority. Next: bounded pending accounting and continuity boundaries under prolonged outage, then in-flight baseline/retry composition. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 compact forgotten accounting primitive, 2026-10-20

`AccountingInventory` now drops an evicted fact/audit Python item while keeping its sequence pending; only an exact `forgotten_through` membership from a trusted matched SQL callback settles missing pending positions as loss-declared. Explicit retained positions remain pending. A 10,000-item outage regression, generated interleavings and mismatch/active-writer cases pass; full V3 2,793 passed (seed 3145), mypy 79 sources, Ruff and nine selected inventory mutants pass. See `testing/A2_COMPACT_PENDING_ACCOUNTING.md`. Next: connect real queue evictions to this proof, coalesce loss obligations and bound continuity cycle markers; then in-flight baseline/retry composition. No A1 producer/coverage authority. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 single-cycle owner compaction, 2026-10-20

`OverflowCycleOwner` now connects actual evictions to compact forgotten accounting, retains only queued fact records and coalesces loss obligations per stream/global epoch; `CycleAppendAccounting` retains a count rather than all ordinal positions. A 1,000-append stress regression, full V3 2,795 tests (seed 3145), mypy 79 sources, Ruff and 12 selected overflow owner mutants pass. See `testing/A2_COMPACT_PENDING_ACCOUNTING.md`. Next: compact the long-lived in-flight owner, account cycle boundaries inside the 32 MiB queue budget, and compose baseline seeds through in-flight retries. A2 remains open. No A1 producer/coverage authority. Planning read-only at `bea1204`; commit every verified block, no push/merge/deploy.

## Latest next action — A2 in-flight unattempted compaction, 2026-10-20

`InFlightEvictionOwner` now drops actually evicted next-cycle records before follow-up attempt, tracks accepted count separately, coalesces per-cohort loss obligation, and binds a frozen forgotten boundary to the SQL callback. A held first writer with 1,000 append positions now leaves one next fact and a bounded explicit inventory, then commits retained facts and global loss. Full V3 2,796 tests (seed 3145), mypy 79 sources and 22 selected owner mutants passed. See `testing/A2_COMPACT_PENDING_ACCOUNTING.md`. Next: test late loss while a follow-up write is active, compact attempted cohorts over repeated uncertain retries, account cycle markers in the shared 32 MiB queue, and compose in-flight baseline seeds. A2 remains open; no A1 producer/coverage authority. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — A2 settled follow-up with late loss, 2026-10-20

`InFlightEvictionOwner` now releases confirmed follow-up fact records when a later cycle is already admitted, preserving only that later cohort's loss bounds. The first held SQL callback freezes its forgotten prefix; a second callback accounts facts discarded during the hold. Full V3 2,797 tests (seed 3145), mypy 79 sources and 24 selected owner mutants pass. See `testing/A2_COMPACT_PENDING_ACCOUNTING.md`. Next: repeated failed/uncertain follow-up cohorts with bounded obligations, cycle boundaries inside the shared 32 MiB budget, and in-flight baseline seed composition. A2 remains open, and A1 producer completeness is separate. Planning read-only at `bea1204`; commit verified blocks, no push/merge/deploy.

## Latest next action — planning spec sync and extension namespace, 2026-10-20

The current planning head is `84f5263`. Its V3 specs, backlog, architecture recap and validator were copied exactly in `cdbfb59`; the validator reports 9 layers and 0 open CA4 issues. The following implementation slice aligns CA4-127 and the existing Layer-0 producer composition with CA4-129: `extension` is fact-only; `ext.*` claims are reserved and an extension owner can claim only its own three-segment namespace. `ConfigurationLayer` remains layer2–layer6. See `testing/SPEC_SYNC_EXTENSION_NAMESPACE.md` and `WORKING_CONTEXT.md` for tests and limits. After committing this verified slice, resume A2: repeated uncertain cohorts with bounded obligations, cycle markers in the 32 MiB queue budget and in-flight baseline seed composition. A1 producer completeness remains separate. Do not push, merge or deploy.

## Latest next action — A2 linear backlog composition, 2026-10-20

`InFlightEvictionOwner` now groups pending facts into cycle batches in one pass and closes each cycle without scanning all retained facts. A 100-cycle SQLite regression, 2,819 full V3 tests (seed 3145), mypy 79 sources, Ruff and 26 selected owner mutants passed. See `testing/A2_BATCH_COMPOSITION_PERFORMANCE.md`. Next: compact repeated uncertain follow-up cohorts, charge continuity markers to the shared 32 MiB budget, then compose baseline seeds through in-flight retries. Do not infer complete A2, A1 authority or live HA speed from the isolated grouping benchmark. No push, merge or deployment.

## Latest next action — A2 indexed staged binding lookup, 2026-10-20

`InFlightEvictionOwner` now builds a staged binding dictionary and resolves each admitted fact in expected O(1) instead of scanning all streams. The 256-stream comparison test, 2,820 full V3 tests (seed 3145), mypy 79 sources, Ruff and 27 selected owner mutants passed. See `testing/A2_BATCH_COMPOSITION_PERFORMANCE.md`. Next A2 obligations are repeated uncertain-cohort compaction, continuity marker charging to the shared 32 MiB budget and in-flight baseline seed composition. These remain required before A2 closure. No push, merge or deployment.

## Latest next action — A2 absent follow-up compaction, 2026-10-20

After a serialized probe proves an uncertain follow-up absent, `InFlightEvictionOwner` now forgets its subsequently discarded attempted facts only after queue loss coverage is checked. Two consecutive pre-COMMIT follow-up failures with later state eviction leave one retained owner record after each probe and end with all four cycle markers and accounting resolved. Full V3: 2,822 passed (seed 3145); mypy 79 sources, Ruff and 28 selected owner mutants passed. See `testing/A2_REPEAT_UNCERTAIN_COMPACTION.md`. Next: charge cycle markers to the shared 32 MiB queue, compact long exact-predecessor proof chains, and compose in-flight baseline seeds. A2 remains open. No push, merge or deployment.

## Latest next action — A2 iterative predecessor proof, 2026-10-20

`QueueAttemptBatchWrite` now validates and probes exact predecessor chains
iteratively, oldest first. A 90-cycle regression failed on the previous code
with `RecursionError` and now passes; 2,830 full V3 tests, mypy 79 sources,
Ruff and 19 selected compositor mutants passed. See
`testing/A2_ITERATIVE_PREDECESSOR_PROOF.md`. Next: connect real continuity
boundaries and their canonical bytes to the shared queue, then bound memory
and cost of repeated unresolved predecessor proofs. A2 remains open; no
push, merge or deployment.

## Latest next action — A2 canonical cycle boundary, 2026-10-20

`PreparedPendingCycleMarker` now carries real canonical bytes and the
completed cycle's post-fact queue position into the pure overflow planner.
Ordinary protection and individual global FIFO eviction have real-marker
tests. Full V3: 2,837 passed (seed 3145), mypy 80 sources, Ruff and four
selected mutants passed. See `testing/A2_CANONICAL_CYCLE_BOUNDARY.md`.
Next: store and charge markers in `FactRetryQueue`, including in-flight
eviction and matched SQL receipt; this preparation alone does not complete
the shared 32 MiB budget. A2 remains open. No push or merge.

## Latest next action — A2 shared cycle-boundary queue, 2026-10-20

`FactRetryQueue` now admits prepared cycle markers into the same canonical
byte budget as facts and loss metadata. Prefix leases and acknowledgement
carry markers; ordinary overflow protects them, exceptional global overflow
evicts oldest individual items, and closure waits for pending markers. Full
V3: 2,847 passed (seed 3145), mypy 80 sources, Ruff and 20 selected queue
mutants passed. See `testing/A2_SHARED_BOUNDARY_QUEUE.md`. Next: compose
leased markers with matching cycle facts and SQL commit/receipt in the owner,
then bound repeated unresolved proof-chain memory. A2 remains open. No push
or merge.

## Latest next action — A2 leased marker SQL match, 2026-10-20

`QueueAttemptBatchWrite` now rejects an omitted or equal-copy marker from a
queue boundary lease. Its original marker must be in the cycle transaction
or an exact committed predecessor. Real SQLite tests cover a marker-only
cycle and a proven two-cycle chain. Full V3: 2,849 passed (seed 3145), mypy
80 sources, Ruff and 20 selected compositor mutants passed. See
`testing/A2_LEASED_BOUNDARY_SQL_MATCH.md`. Next: have the owners admit and
account those markers through queue, SQL and matched receipt; then bound
unresolved proof-chain memory. A2 remains open. No push or merge.

## Latest next action — A2 lost boundary accounting, 2026-10-20

`AccountingInventory` now permits a continuity boundary discarded by
exceptional global overflow to resolve as `loss_declared`; a separate loss
declaration still requires a written receipt. A real SQLite inventory test
and selected mutant pass, along with 2,850 full V3 tests (seed 3145), mypy
80 sources and Ruff. See `testing/A2_LOST_BOUNDARY_ACCOUNTING.md`. Next:
connect the queue marker lease and its loss outcome to an owner that composes
the exact SQL transaction and settles only after its matched receipt. A2
remains open. No push or merge.

## Latest next action — A2 charged marker in overflow owner, 2026-10-20

`OverflowCycleOwner` now admits its cycle marker to the shared queue and
binds the leased original to its atomic fact/marker SQL write. If global
overflow loses the marker, it declares the loss without writing a false
successful cycle and settles the continuity obligation only on the matched
receipt. The overflow index distinguishes cycle intake from later marker
completion. Full V3: 2,850 passed (seed 3145); mypy 80 sources, Ruff,
14 owner, 13 overflow and four marker mutants passed. See
`testing/A2_OVERFLOW_OWNER_CHARGED_MARKER.md`. Next: integrate charged
markers in the other cycle owners, then bound unresolved predecessor-chain
memory. A2 remains open. No push or merge.

## Latest next action — A2 charged marker in loss-free owner, 2026-10-20

`LossFreeCycleOwner` now admits and charges every completed marker, including
an empty cycle, leases the original marker with its facts and acknowledges
only after the matched SQLite receipt. It refuses loss-free success if the
marker overflows. Full V3: 2,851 passed (seed 3145); mypy 80 sources, Ruff
and 11 selected owner mutants passed. See
`testing/A2_LOSS_FREE_OWNER_CHARGED_MARKER.md`. Next: bring the multi-cycle
in-flight owner onto shared marker admission and settlement, then bound
unresolved proof-chain memory. A2 remains open. No push or merge.

## Latest next action — A2 absent evicted predecessor boundary, 2026-10-20

`QueueAttemptBatchWrite` now permits an absent predecessor cycle to omit
its evicted marker only with the original prepared boundary and a global
loss declaration covering intake through completion. Real SQLite proves
that only the new cycle marker becomes durable; 2,852 full V3 tests,
mypy 80 sources, Ruff and 21 selected compositor mutants pass. See
`testing/A2_ABSENT_EVICTED_PRIOR_BOUNDARY.md`. A trial of directly charging
the in-flight owner's old marker was reverted after it exposed this missing
SQL case. Next: connect the multi-cycle owner to this proof and account for
retained versus evicted marker cohorts. A2 remains open. No push or merge.

## Latest next action — A2 in-flight charged boundaries, 2026-10-20

`InFlightEvictionOwner` now admits, charges, leases and matches original cycle
boundaries. Global overflow may discard a marker only with cycle-wide loss
coverage; its continuity obligation then resolves as `loss_declared` on a
matched receipt. Full V3: 2,852 passed (seed 3145); mypy 80 sources, Ruff,
diff check and 32 selected owner mutants passed. See
`testing/A2_INFLIGHT_CHARGED_BOUNDARIES.md`. Next: bound repeated unresolved
exact-predecessor proof-chain memory, then audit A2 against Layer 0. A2 remains
open. No push or merge.

## Latest next action — A2 uncertain exact-prefix settlement, 2026-10-20

When an uncertain follow-up proves exact and a later cycle is waiting, the
in-flight owner now accounts and acknowledges the exact prefix before writing
the later cohort. It releases the predecessor chain and preserves later loss
metadata. Full V3: 2,854 passed (seed 3145); mypy 80 sources, Ruff, diff
check and 33 selected owner mutants passed. See
`testing/A2_UNCERTAIN_PREFIX_SETTLEMENT.md`. Next: audit A2 against Layer 0
acceptance and resolve any remaining required gaps. No push or merge.

## Latest next action — A2 contract audit, 2026-10-20

A2 queue/SQL/owner/accounting mechanisms were reviewed against planning Layer 0
§§4.2/4.4/4.6 at clean `4b70938`; no concrete implementation mismatch was
found. See `testing/A2_CONTRACT_AUDIT.md`. The A2 mechanism is available to
A3. Live HA and health wiring remain A4. Planning finding `F-L0-06` remains
pending and must be resolved before the A3 watermark rule is made definitive.
This documentation-only audit did not rerun runtime tests. Next: read the A3
contract closure and implement its verified blocks. No push or merge.

## Latest next action — F-L0-06 resolved, 2026-10-20

Planning commit `e92234c` resolves the hold-audit watermark restatement in
Layer 0 §6.4/§13 and records semantic scenarios in
`docs/specs/v3/reviews/resolutions/F-L0-06.md`. A discarded audit event waits
for its durable loss boundary; the historical interval remains incomplete.
The implementation A2 accounting already follows this rule. This handoff
changed documentation only and reran no runtime tests. Next: read the current
A3 owning specification and dependency closure, then implement its verified
blocks. No push or merge.

## Latest next action — A2 mechanism review complete, 2026-10-20

The critical A2 review at implementation `f9f7ad7` and planning `e92234c`
found no concrete storage-mechanism defect; the full V3 suite passed 2,854
tests with seed 3145. Read `testing/A2_CRITICAL_REVIEW_20261020.md` for its
explicit A1/A4 integration boundaries. A2 is closed as the mechanism
dependency for A3. Next: start A3 with the current Layer 0 §4.4 owning text
and registry dependency closure. No push or merge.

## Latest next action — A3 watermark owner, 2026-10-21

`ContinuityWatermarkOwner` now persists a complete accepted prefix through a
matched SQLite receipt and retains the exact barrier across uncertain writes.
Full V3 2,864 passed at seed 3145; mypy 81 sources, Ruff and four selected
mutants passed. See `testing/A3_WATERMARK_OWNER.md`. A3 is open: next build
the bounded durable historical reader with independent retention and typed
observation coverage, after reading Layer 0 §§4.0–4.4/4.6 and dependencies.
No push or merge.

## Latest next action — A3 one-transaction historical read, 2026-10-21

`ReadHistoricalResult` validates staged partial readers and composes every
retention/continuity proof with committed facts inside one explicit SQLite
transaction; see `testing/A3_HISTORICAL_READ_OWNER.md` and the final
`WORKING_CONTEXT` checkpoint. Next: supported-window metadata pruning,
maintenance/read integration and critical A3 review. Planning `23d3e9d`
remains authoritative and read-only. No push or merge.

## Latest next action — A3 ordinary stream-loss read, 2026-10-21

`ReadStreamQueueLossCoverage` reads required ordinary overflow streams from
durable SQLite metadata with conservative missing/corrupt/pending handling.
It is partial coverage; global overflow, baseline validity, source gaps,
retention and record retrieval remain A3 work. Full V3 2,878 passed with
seed 3145; mypy 82 sources, Ruff and four selected mutants passed. See
`testing/A3_STREAM_QUEUE_LOSS_READ.md`. Next: global overflow epoch and
per-key baseline coverage after reading current Layer 0 §§4.4/4.6 and
dependencies. No push or merge.

## Latest next action — A2 historical seed proof corrected, 2026-10-21

A3 design found an A2 historical proof gap: the current-only baseline index
lost older epoch seed references. The atomic per-epoch ledger now preserves
the first valid seed and is documented in
`testing/A2_HISTORICAL_BASELINE_PROOF.md`; the critical A2 review has an
addendum. Full V3 2,882 passed (seed 3145), mypy 82 sources, Ruff and four
mutants passed. Next: A3 global overflow coverage must read and validate
these references, then retention/record retrieval; prune ledger rows only
when no supported read can require them. No push or merge.

## Latest next action — A3 global overflow coverage, 2026-10-21

`ReadGlobalQueueCoverage` combines durable global epochs, closure receipts
and per-key historical seed references as a partial coverage input. It
validates exact committed seed evidence and keeps later epochs independent.
See `testing/A3_GLOBAL_QUEUE_COVERAGE.md` and the last `WORKING_CONTEXT`
checkpoint for final gate results. Next: build process/clock/source coverage,
retention and record retrieval before claiming A3 complete. No push or merge.

## Latest next action — planning 23d3e9d reconciled, 2026-10-21

Read `testing/SPEC_RECONCILIATION_20261021.md`. Planning is authoritative
at `23d3e9d` and read-only. Before resuming A3, fix the missing reserved
`system.health` claim and duplicate Sensor read-path admission in separate
verified blocks, each with a failing regression first. Then resume A3's
process/clock/source coverage, retention and typed record retrieval. No
push, merge or deploy.

## Latest next action — A3 durable clock-gap read, 2026-10-21

Planning `23d3e9d` is authoritative and read-only. `ReadClockGapCoverage`
reads durable clock boundaries as one partial coverage source; see
`testing/A3_CLOCK_GAP_READ.md`. The spec reconciliation and two corrections
are recorded in the latest `WORKING_CONTEXT` checkpoints. Next: assemble
process/clock/queue/global and source coverage, then retention and typed
record retrieval. Do not claim A3 complete yet. No push or merge.

## Latest next action — A3 retention assessment, 2026-10-21

`assess_retention_coverage` now applies the Layer-0 per-stream rules from
explicit time-floor, early-pruning and state-predecessor evidence. See
`testing/A3_RETENTION_ASSESSMENT.md`. It does not read or prune SQLite.
Next: durable retention metadata/pruning and a typed fact reader, then
compose coverage with records. Planning `23d3e9d` is authoritative and
read-only. No push or merge.

## Latest next action — A3 canonical queued-fact decoder, 2026-10-21

`decode_queued_fact` validates exact canonical persisted facts and uses a
caller-supplied staged value decoder to restore named frozen values; see
`testing/A3_QUEUED_FACT_CODEC.md`. Next: durable record selection,
retention/pruning metadata and source availability before composing a full
historical result. Planning `23d3e9d` is read-only. No push or merge.

## Latest next action — A3 durable record selection, 2026-10-21

`ReadHistoryRecords` retrieves declared committed state/event streams and
state predecessors with an expression index; see
`testing/A3_HISTORY_RECORD_SELECTION.md` and the last `WORKING_CONTEXT`
checkpoint for final gate results. This is record selection only. Next:
durable retention/pruning metadata and required-source availability, then
combine all A3 inputs into one typed historical result. Planning `23d3e9d`
remains authoritative and read-only. No push or merge.

## Latest next action — A3 source availability assessment, 2026-10-21

`assess_source_availability` projects unavailable state intervals and
separately supplied source-age gaps into partial coverage; see
`testing/A3_SOURCE_AVAILABILITY.md` and the final `WORKING_CONTEXT`
checkpoint. Next: durable source-age gap boundaries/reader and retention
metadata/pruning, then compose the full typed historical result. Planning
`23d3e9d` remains authoritative and read-only. No push or merge.

## Latest next action — A3 durable source-age gaps, 2026-10-21

`sqlite_source_age_gaps.py` writes and reads durable source-age boundaries;
see `testing/A3_SOURCE_AGE_GAP_SQL.md` and final `WORKING_CONTEXT` checkpoint.
Next: durable retention metadata/pruning, then compose all A3 coverage and
selected records into the typed historical result. Planning `23d3e9d` is
authoritative and read-only. No push or merge.

## Latest next action — A3 early-pruning metadata, 2026-10-21

`sqlite_retention_markers.py` persists and reads per-stream last early-pruned
fact instants; see `testing/A3_EARLY_PRUNING_MARKERS.md` and the final
`WORKING_CONTEXT` checkpoint. Next: effective retention floor and atomic
pruning owner, then compose the typed historical result. Planning `23d3e9d`
is authoritative and read-only. No push or merge.

## Latest next action — A3 retention time floors, 2026-10-21

`retention_time_floors.py` computes default/declared per-type floors and
`sqlite_retention_time_floors.py` preserves prior time-pruning cutoffs; see
`testing/A3_RETENTION_TIME_FLOORS.md` and the final `WORKING_CONTEXT`
checkpoint. Next: atomic background pruning with protected latest state,
count/global pressure and coverage markers; then compose the typed read.
Planning `23d3e9d` is authoritative and read-only. No push or merge.

## Latest next action — A3 ordinary time pruning, 2026-10-21

`PruneExpiredFacts` performs ordinary time-based deletion in one transaction
with cutoff update, protecting each latest state; see
`testing/A3_TIME_PRUNING.md` and final `WORKING_CONTEXT` checkpoint. Next:
per-type count ceiling and global watermark with stream-scoped early-pruning
markers, then typed historical-result composition. Planning `23d3e9d` is
authoritative and read-only. No push or merge.

## Latest next action — A3 per-type count ceiling, 2026-10-21

`count_pruning.py` applies the 50,000-record per-type ceiling with protected
latest state and atomic stream-scoped early-pruning markers; time pruning
shares its validated inventory. See `testing/A3_COUNT_PRUNING.md` and final
`WORKING_CONTEXT` checkpoint. Next: 512 MiB global watermark and typed
historical-result composition. Planning `23d3e9d` is authoritative and
read-only. No push or merge.

## Latest next action — A3 global retention watermark, 2026-10-21

`global_retention_watermark.py` prunes globally oldest eligible facts using
the measured fact table and index footprint, with protected latest state and
atomic stream markers. See `testing/A3_GLOBAL_RETENTION_WATERMARK.md` and
final `WORKING_CONTEXT` checkpoint. Next: typed historical-result composition,
then integrate the A3 maintenance/read owners and metadata pruning. Planning
`23d3e9d` is authoritative and read-only. No push or merge.

## Latest next action — A3 typed historical result composition, 2026-10-21

`historical_result.py` assembles selected facts and independent coverage
evidence into `HistoricalReadResult`; see `testing/A3_HISTORICAL_RESULT.md`
and the final `WORKING_CONTEXT` checkpoint. Next: one SQLite owner that
reads all A3 evidence in one transaction, then metadata pruning and a
critical A3 review. Planning `23d3e9d` is authoritative and read-only.
No push or merge.

## Latest next action — A3 obsolete early-pruning markers, 2026-10-21

`PruneObsoleteEarlyMarkers` removes a marker only after an applied ordinary
time cutoff makes it irrelevant, with a later protected latest state required
for state streams; see `testing/A3_PRUNE_RETENTION_METADATA.md` and the
final `WORKING_CONTEXT` checkpoint. Next: source-age and historical baseline
metadata pruning, maintenance integration and critical A3 review. Planning
`23d3e9d` remains authoritative and read-only. No push or merge.

## Latest next action — A3 source-age metadata pruning, 2026-10-21

`PruneSourceAgeGaps` removes closed source-age gaps outside staged supported
windows, and a durable per-stream floor makes older reads untrusted; see
`testing/A3_PRUNE_SOURCE_AGE_GAPS.md` and the final `WORKING_CONTEXT`
checkpoint. Next: historical baseline reference pruning, maintenance
integration and critical A3 review. Planning `23d3e9d` remains authoritative
and read-only. No push or merge.

## Latest next action — A3 pruned historical seed proof, 2026-10-21

The global-overflow reader now accepts a durable historical seed ledger when
time/count pruning legitimately removed its fact, but still rejects an
unexplained absence; see `testing/A3_PRUNED_SEED_PROOF.md` and the final
`WORKING_CONTEXT` checkpoint. Next: bounded historical seed-reference
pruning, maintenance integration and critical A3 review. Planning `23d3e9d`
remains authoritative and read-only. No push or merge.

## Latest next action — A3 later-epoch historical seed, 2026-10-21

A later epoch's valid acknowledged seed now ends the earlier unseeded gap
for that key; see `testing/A3_LATER_EPOCH_SEED.md` and the final
`WORKING_CONTEXT` checkpoint. Next: bounded historical seed-reference
pruning, maintenance integration and critical A3 review. Planning
`23d3e9d` remains authoritative and read-only. No push or merge.

## Latest next action — A3 historical seed-reference pruning, 2026-10-21

`PruneHistoricalBaselineSeeds` removes a superseded historical reference
only when the later valid seed is outside all staged supported windows;
see `testing/A3_PRUNE_HISTORICAL_SEEDS.md` and the final
`WORKING_CONTEXT` checkpoint. Next: one ordered A3 maintenance owner and
critical A3 review. Planning `23d3e9d` remains authoritative and read-only.
No push or merge.

## Latest next action — A3 startup schema integration, 2026-10-21

HA startup now stages and checks the A3 historical schema and lookup index
in its atomic schema transaction; see `testing/A3_STARTUP_SCHEMA.md` and
the final `WORKING_CONTEXT` checkpoint. Next: one ordered background A3
maintenance owner, then critical A3 contract review. Planning `23d3e9d`
remains authoritative and read-only. No push or merge.

## Latest next action — A3 ordered history maintenance, 2026-10-21

`MaintainHistory` composes A3 fact and metadata pruning in one background
writer transaction, with exact durable inventory and rollback on late
failure; see `testing/A3_HISTORY_MAINTENANCE.md` and the final
`WORKING_CONTEXT` checkpoint. Next: critical A3 contract review and A2/A4
integration boundary. Planning `23d3e9d` remains authoritative and
read-only. No push or merge.

## Latest next action — A3 accounted-watermark read gate, 2026-10-21

The historical result now requires a durable, matched accounted watermark
through its requested end; missing or lagging proof is unknown. See
`testing/A3_WATERMARK_READ_GATE.md` and the final `WORKING_CONTEXT`
checkpoint. Next: finish critical A3 contract review and record A4 wiring
boundaries. Planning `23d3e9d` remains authoritative and read-only.
No push or merge.

## Latest next action — A3 mechanism review complete, 2026-10-21

The critical A3 review at implementation `b8d2efe` and planning `23d3e9d`
found no remaining concrete storage/history mechanism mismatch after the
verified corrections. Read `testing/A3_CRITICAL_REVIEW_20261021.md` for the
explicit A4 integration boundaries. A3 is closed as the mechanism
dependency; next read A4's current authoritative contract closure before
its first verified implementation block. No push or merge.
