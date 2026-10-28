# V3 implementation working context

Current state only. This file is **overwritten**, not appended: keep it under ~200 lines.
Per-slice detail belongs in its evidence record (`testing/` at the repository root for
recent C1 work, `docs/v3/testing/` for earlier blocks). Approved implementation decisions
live in `IMPLEMENTATION_DECISIONS.md`; CA4 alignment status in `CA4_RECONCILIATION.md`;
phase plan and acceptance criteria in `DEVELOPMENT_PLAN.md`. The full history up to
2026-10-27 is in `archive/WORKING_CONTEXT_2026-10-13_to_2026-10-27.md` — read it only to
answer a specific historical question, never as bootstrap.

## How to update (end of every slice, before yielding on unfinished work)

1. Rewrite "Verified state" and "Current slice" in place; do not add a new dated section.
2. Move a finished slice to one line in "Recently completed" (drop the oldest beyond 10;
   Git and evidence records keep the detail).
3. A developer-approved implementation decision goes to `IMPLEMENTATION_DECISIONS.md`;
   a question awaiting the developer goes under "Open decisions".
4. Never claim a test ran when it did not; say "not run".

## Verified state — 2026-10-28

- Implementation: `feat/v3-implementation`, P-12 package cleanup verified.
  Last full V3 suite: 4,472 passed (seed 3145); Ruff lint/format and mypy
  on 268 sources passed. No live HA test in the review cleanup slices.
- A2 is complete to Layer 0; A4 mechanisms are verified in isolation. C1
  has Layer-2 registry generation, typed impact/fingerprints, archive restage,
  supported Layer-4 semantic state generation, and a staged Layer-2/4 source
  union. Composed activation and complete consumer bindings remain open.
- The four implemented core Formula entries include weighted physical evidence
  and solar incidence. The solar validator uses the frozen Opening/orientation;
  its generated Sun pair has candidate and cycle fingerprints, one HA read,
  trusted observer-location identity, and real Sensor/Fusion registrations.
  Latest evidence: `testing/C1_SOLAR_SOURCE_REGISTRATION_INTEROP.md`.
- Opening composed names have stable Room collision references and effective
  names at render time. Reaction presentation awaits its real Layer-5 catalog.
- Planning (read only): `../ha-heima-component-v3-planning`, branch
  `feat/v3-planning`, HEAD `e5695446`. CA4-165 fixes core household
  FactSource provenance; reconciliation is in `CA4_RECONCILIATION.md`.
- Plan position (`DEVELOPMENT_PLAN.md`): A1 acceptance waits for C3/D1;
  A2 complete; A3 mechanism closed; A4 isolated mechanisms complete; B1 real
  HA Sensor/calendar ingress lab-verified, not active-generation bound; C1 in
  progress; C2/C3/D1/D2 not started.

## Current slice — P-12 HA adapters complete

Removed 64 internal TypeError guards in `adapters/ha/`, converted two semantic
binding fallbacks to ValueError, and retained 15 boundary/value/constructor
checks. Full V3: 4,472 passed (seed 3145); Ruff lint/format and mypy on 268
sources passed. Baseline 663 guards / 41 unimported modules. Classification:
`testing/CODE_REVIEW_P12_HA_ADAPTERS.md`. Next: queue item 5, then item 6;
stop before C1.

## Next action

Developer queue from the 2026-10-28 code review. Do these items in this order, before
any new C1 mechanism slice. Each item is its own slice with evidence and commit.

0. **Completed: close the in-progress slice.** It is uncommitted: `stage_core_registry_candidate`
   in `runtime/core_formula_bootstrap.py`, `tests/v3/runtime/test_core_registry_staging_owner.py`,
   and the clarification `clarifications/CA4_158_CORE_HOUSEHOLD_SOURCE_PROVENANCE.md`.
   Full V3 passed with it at 4,801 on 2026-10-28 (Claude, read only); mypy was not run.
   Apply P-12 to the new code first. The `type(core_unit_registry) is not ...` guard is
   internal; remove it and its test, if any. Then commit. Commit the review's doc changes
   (`AGENTS.md`, `CODE_RULES.md`, `IMPLEMENTATION_DECISIONS.md`, `DEVELOPMENT_POLICY.md`,
   `DEVELOPMENT_PLAN.md`, `TEST_ENVIRONMENT.md`, `testing/MUTATION_EVIDENCE_GATE.md`, this
   file) as a separate `docs(v3)` commit. New rules in force from now on: P-12 to P-15
   and C-04 to C-07 in `IMPLEMENTATION_DECISIONS.md`.
1. **Completed: verify Actuator source provenance (review item 3).** `layer2_actuator_registrations.py`
   assigns `FactSource("system", actuator_id, "channel_observation", "heima", ...)` and calls
   it the "existing provenance shape". Trace where that shape was first introduced and
   whether a spec section (Layer 0 §5, §5.1.1.1; Layer 2 §2.4) or an approved decision
   fixes `kind`, `source_id`, `source_type` and `actor_type` for channel observations.
   If neither fixes them, this is the same gap as CA4-158. Extend that clarification to
   cover Actuator channels; do not change the code until the developer answers. Report
   the result either way. No code change is expected unless a contradiction with the spec
   is found.
2. **Completed: switch to mutmut (C-05; R-15 records why).** Delete the 197 `tests/v3/mutation_*.py`
   scripts, `tests/v3/mutation_result.py` and `tests/v3/test_mutation_result.py`. In
   `pyproject.toml`, drop the hand-maintained `only_mutate` list so that all of
   `custom_components/heima/v3` can be mutated, and select the scope at run time by mutant-name
   pattern. Verify the configuration once on one module: run it, and record generated, killed and
   message-only survivors in one line in the slice evidence. Remove any instruction in
   `tests/v3/README.md` that refers to the scripts. Earlier evidence records stay as history.
3. **Completed: code-economy metrics and `vulture` (P-15, C-07).** Add `vulture` to
   `requirements-v3-dev.in` and regenerate the hash-pinned lock (`TEST_ENVIRONMENT.md`).
   Write `scripts/v3_code_economy.py`, read only and stdlib plus vulture. It reports:
   (a) internal `type(...) is`/`is not` comparisons and `raise TypeError` outside the P-12
   allowed paths; (b) V3 modules reachable from `custom_components/heima/__init__.py` by
   imports, against modules reachable only from tests, and modules with no production importer,
   with line counts; (c) `vulture` findings at confidence ≥ 80; (d) evidence-file count and
   bytes; (e) test/production line ratio. Store a baseline JSON. `--check` fails if (a)
   or the count of modules with no production importer grows. (a) is the guard for item 4.
   Use focused behavioral tests only; this is tooling (P-14).
4. **Completed: P-12 runtime-guard cleanup (review item 1).** Slice by package, in this order:
   `runtime/`, `storage/` (excluding `decode_*`, `read_*` and codecs), `contracts/`, then
   `adapters/ha/` (HA inputs: keep). Rules are in `CODE_RULES.md`. For every removed guard,
   delete the test that only asserts that `TypeError`. Keep immutability tests (`MappingProxyType`
   writes raising `TypeError`) and private-constructor tests. This refactor removes only
   misuse rejection: the five-method evidence reduces to a classification table of kept and
   removed guards per package, with counts. Gate per slice: full V3 suite, Ruff, mypy.
   Lower the item-3 baseline after each package.
   **Method (developer/Claude, after the 2026-10-28 dry run).** Do not remove all guards at once.
   Claude classified the 591 `if <test>: raise TypeError` blocks in `runtime/` by AST:
   225 have a subject that is a parameter or field whose annotation equals the checked class;
   179 are compound or `callable`/`isinstance` tests; 107 check a loop element or a computed
   value; 62 check a parameter declared as a generic, union or protocol (often `tuple[...]`
   checked as `tuple`); 11 have a subject declared `object`/`Any`; 7 check a primitive on a
   `Literal`/`str` field. Proceed in passes, each its own commit:
   - **Pass A, mechanical:** the subject is a parameter or `self.<field>`, and the checked
     class equals the annotation or its generic origin (`tuple[X, ...]` → `tuple`,
     `frozenset[X]` → `frozenset`). Remove the whole `if` block. Expected result: no mypy change.
     A mypy error means the check was narrowing: restore that block and move it to pass D.
   - **Pass B:** loop elements whose container annotation already fixes the element type
     (`for x in xs` with `xs: tuple[X, ...]`) are redundant like pass A.
   - **Pass C, compound tests:** split them. Remove only the atoms that are redundant under A/B.
     A remaining semantic atom (emptiness, range, membership, `callable` of a declared
     `Callable`) stays. If it checks a value rather than a type, it raises `ValueError`.
   - **Pass D, narrowing (`object`/`Any`/union subjects, mypy errors from A):** first try
     to tighten the annotation at the source so that callers pass the typed value. Keep the check
     only if the value really arrives untyped (decoded data, HA input, formula
     configuration from a registry) and record it as a P-12 boundary.
   Test failures caused by removed guards are **expected**. A test whose purpose is to assert that
   `TypeError` is deleted, and a parametrized row is removed from its table. Stop only
   for a failure that asserts something else (a semantic error, a state, a value): that
   means the guard also carried a semantic rule, so keep or convert that part.
   Expected outcome per pass: the count of tests removed, guards removed and guards kept with a
   reason class, in the commit message (C-06).
5. **Test-helper decoupling (review item 4, C-04).** 25 test modules import private
   helpers from other test modules (top: `test_registry_candidate` ×11,
   `test_semantic_static_candidate` ×7, `test_continuity_accounting` ×6,
   `test_sensor_staging` ×6). Move the shared builders to `tests/v3/support/` with public
   names. This is a pure test refactor: same test count, no assertion changes.
6. **Consumer classification (P-13): report only.** For each module that the item-3 script
   lists with no production importer (41 at 2026-10-28, e.g. `storage/inflight_eviction_owner.py`,
   `storage/overflow_cycle_owner.py`, `adapters/ha/resource_probe.py`), say whether it is
   (i) needed by a named C2/C3/D1 consumer (cite the plan/spec section), (ii) a test-only
   duplicate of another path, or (iii) speculative. Also check whether the fail-closed
   `self._blocked = True; raise` pattern in 9 modules is one Layer 0 rule (cite it) that
   should have one owner, or distinct rules. Write the result to
   `testing/CODE_ECONOMY_CLASSIFICATION_20261028.md`. Delete or refactor nothing:
   the developer decides.
7. **Then stop and wait for the developer's direction on scope** (see Open decisions)
   before resuming the C1 items below.

Previously queued C1 work (on hold until item 7 is resolved):

1. Build the remaining core household Layer-2 producer registrations and connect the core
   Formula factory and prepared Sun pair owner to the composed lifecycle with
   trusted HA observer-location snapshot capture. Continue
   Layer-5 Reaction catalog/locale support for CA4-163/164 when its real stager exists.
2. Stage the remaining validated Layer-3–7 consumer bindings needed for composed
   impact, including Layer-4 signal/previous-cycle support when its real stager
   exists. Complete Layer-3 family admission, then promote its resolved source
   uses to validated consumer bindings. Bind genuine Layer-2–6 records to one
   durable manifest and cycle-boundary activation. Wire the Layer-4 archive
   restaging pair into bootstrap, then handle code-upgrade invalidations and diagnostics
   (CA4-157/158/161). The plan labels these dependencies C2/C3.
3. Connect authenticated direct-command/physical-control provenance to the
   registered HA Actuator channel ingress. Review remaining Layer 0 §3.5 timing
   paths against live HA intake.

## Known open work and limitations (not decisions)

- Trusted HA freshness proof and exhaustive gap reporters (process interruption,
  source age, queue overflow) are not wired; hot history cannot be certified complete.
- Layer-3–7 validated consumer-binding exports do not exist yet; Layer-3
  source-use extraction is only a prerequisite
  (`testing/C1_CONSUMER_BINDING_READINESS.md`).
- Full CA4-161 Layer-4 acceptance still needs explicit signal-slot definitions,
  zone membership, a valid previous-cycle/parameter-bearing kind and bootstrap
  upgrade impact. Current stagers reject unsupported shapes.
- Calendar archive code-upgrade invalidation still needs composed bootstrap staging
  and diagnostic ownership (CA4-157/158).
- `NoOutcome` has a registered family gate, but no full learning-type registry
  or admitted learner instance uses it yet.
- Reaction composed-name collisions need the real Layer-5 catalog, core label
  resources and subject effective-name renderer (CA4-163/164).
- Mass eviction latency: accepted limitation (`IMPLEMENTATION_DECISIONS.md` S-04).
- CT-4 release gate: automatic comfort-trajectory action needs frozen numerical
  calibration and reproducible evidence before release (phase D).

## Open decisions

- **Actuator channel FactSource provenance:** awaiting developer decision in
  `clarifications/CA4_158_CORE_HOUSEHOLD_SOURCE_PROVENANCE.md`. CA4-165
  resolved the separate core household producer question.
- **Scope and code economy:** the developer is reviewing how to stop writing code that does
  not serve a current consumer (2026-10-28 review). Do not start new C1 mechanisms
  until this is settled.

## Recently completed (newest first)

- P-12 storage (`testing/CODE_REVIEW_P12_STORAGE.md`).

- P-12 runtime pass D (`testing/CODE_REVIEW_P12_RUNTIME_PASS_D.md`).

- P-12 runtime pass C (`testing/CODE_REVIEW_P12_RUNTIME_PASS_C.md`).

- P-12 runtime pass B (`testing/CODE_REVIEW_P12_RUNTIME_PASS_B.md`).

- P-12 runtime pass A (`testing/CODE_REVIEW_P12_RUNTIME_PASS_A.md`).

- Code-economy script and baseline (`28ea31da`).

- Mutmut migration (`056854fa`).

- Actuator provenance review and clarification (`55463e5`).

- Core Formula candidate entry and CA4-165 reconciliation (`30121c53`).

- Actuator channel source registrations (`testing/C1_LAYER2_ACTUATOR_SOURCE_REGISTRATIONS.md`).
- Live HA name rendering bound for Opening and Reaction (`testing/C1_LIVE_NAME_RENDER_BOUND.md`).
- Reaction composed collision key and effective-subject rendering (`testing/C1_REACTION_COMPOSED_PRESENTATION.md`).
- CA4-164 core descriptor-label resource validator (`testing/C1_CA4_164_CORE_LABEL_RESOURCES.md`).
- CA4-164 Reaction label-source clarification and reconciliation (`testing/C1_CA4_164_RECONCILIATION.md`).
- Solar Sensor/Fusion source registration interoperability
  (`testing/C1_SOLAR_SOURCE_REGISTRATION_INTEROP.md`).
- Layer-2 Fusion source registrations
  (`testing/C1_LAYER2_FUSION_SOURCE_REGISTRATIONS.md`).
- Layer-2 Sensor source registrations
  (`testing/C1_LAYER2_SENSOR_SOURCE_REGISTRATIONS.md`).
- Sun candidate-to-cycle binding (`testing/C1_SOLAR_CANDIDATE_CYCLE_BINDING.md`).
- HA Sun pair cycle admission (`testing/C1_HA_SOLAR_PAIR_ADMISSION.md`).
