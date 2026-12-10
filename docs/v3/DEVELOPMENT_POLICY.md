# V3 implementation policy

Status: mixed. The user approved the five-method testing requirement and the contract-preserving code rules in `CODE_RULES.md`. The developer approved automatic commits after each completed, verified code block on 2026-10-16. Other Git and deployment rules below remain proposals awaiting review; they are not binding merely by appearing here. Source-of-truth statements reflect the V3 specifications. Record new decisions in `WORKING_CONTEXT.md`.

## Sources and scope

- The current authoritative Layer 0–6 and Layer 8 specifications in `../ha-heima-component-v3-planning/docs/specs/v3/` own planned behavior. Read only the relevant owning contract and dependency closure for each slice. The registry is a navigation map, not a substitute for the normative text. The backlog distinguishes approved decisions from open CA4 issues.
- Build the V3 integration from scratch in this worktree, as approved on 2026-10-13. Keep V2 in its own workspace/history as reference; do not import its runtime. Do not alter V2 behavior, active V2 specs, or production data as an incidental part of V3 work. V3 is a clean start; do not create a V2 migration path without a new product decision.
- The approved package boundary is `custom_components/heima/v3/`, with `contracts/`, `runtime/`, `storage/`, and `adapters/ha/`. SQLite is the approved V3 persistence engine. Approved starting design: one local serialized writer outside the HA event loop, the agreed atomic transaction units, WAL with `synchronous=FULL`, and SQLite backup API. Individual module names, SQL schema, concrete worker, checkpoint cadence and HA adapter details remain to be resolved. Record their rationale and rejected alternatives before making a costly choice. Assess reuse of small pure V2 functions individually against V3 semantics and dependencies; do not retain the old runtime to enable reuse.
- Design the Layer 0/1 foundation as pure immutable contracts plus runtime services. Avoid a behavioral import cycle. Keep HA objects and I/O outside pure value construction and the per-cycle hot path. Recheck the authoritative specs before fixing an interface; any newly found contradiction belongs in the specification workflow.

## Work sequence

1. State the bounded task, owning spec sections, dependencies, open issues, acceptance behavior, and expected files. Update the current-task field in `WORKING_CONTEXT.md`.
2. Implement one reviewable vertical slice. If the spec is contradictory or requires an unapproved product choice, stop that dependent behavior, record the exact case, and continue independent work. Do not silently decide a product rule in code.
3. For every code change, derive behavioral tests from the changed behavior. A test must be capable of detecting a meaningful defect in the changed code, not merely repeat its implementation. **Proportional rigor (P-14, 2026-10-28):** the five techniques (**Decision Tables**, **Boundary Value Analysis**, **MC/DC**, **Property-Based Testing**, **Mutation Testing**) are required for decision, safety, authority, persistence-integrity and temporal logic. Wiring, adapters that only translate shapes, registration plumbing and data containers need focused behavioral tests only; the evidence states the classification in one line. The technique-specific requirements are below.
   **Evidence (C-06, 2026-10-28):** results go in the commit message: tests run, results, mutmut line, and gates that were not run. A separate evidence file is written only for a limitation, a non-obvious equivalence, an accepted risk or a decision the developer needs to see, and it is kept under about 40 lines.
4. Run focused tests first. Before declaring a slice ready, run appropriate lint/format/type checks and the agreed V3 integration checks when the slice is integrated with the component. The inherited V2 CI script has been removed; the V3 CI gate is pending. Run `python3 scripts/check_v3_specs.py` in the planning worktree only when changing specs there. Record commands, outcomes, mutation results, and unrun gates separately.
5. Review the diff against the owning contract and acceptance criteria; run `git diff --check`; update `WORKING_CONTEXT.md`.

### Required test design for changed code

- **Decision Tables:** enumerate the relevant conditions, combinations, expected outcomes, and impossible combinations before writing examples. Cover every distinct rule affecting the changed behavior; identify the table rows exercised by tests.
- **Boundary Value Analysis:** exercise values just below, at, and just above each meaningful limit or transition, including empty/maximum shapes and time boundaries where applicable. State why a boundary belongs to the changed contract.
- **MC/DC:** for each compound Boolean decision introduced or changed, demonstrate that each atomic condition independently changes the decision outcome while the other applicable conditions are held fixed. Record the condition/outcome pairs; do not label ordinary branch coverage as MC/DC. **Split by risk (C-09, 2026-12-07):** mutmut does not force one condition to `True` or `False` and does not mutate a bare name condition, so it does not prove MC/DC. `scripts/v3_compound_decisions.py` (an INFO gate in `v3_gates.sh`) lists the compound decisions on changed lines. (a) For a listed decision in safety, authority or persistence-integrity logic, write the MC/DC pairs as rows of a parametrized test (for each atomic condition, two rows that differ only in that condition and give different outcomes) and write one line in the commit message: `MC/DC: <test id>`. Do not write condition/outcome tables in prose. (b) For any other listed decision, where scoped mutmut (C-08) runs on it and leaves no non-equivalent survivor on it, the mutmut line is the evidence; no pairs and no MC/DC line. Where mutmut does not run on it or a non-equivalent survivor is accepted, apply (a).
- **Property-Based Testing:** define invariants or relations that should hold across generated valid and invalid inputs, with reproducible seeds and shrinking where the chosen tool supports them. Properties must assert contract behavior, not reimplement the same algorithm as an oracle.
- **Mutation Testing (C-05, 2026-10-28):** run `mutmut` on the changed functions that hold decision, safety or authority logic. Plumbing and pure data wiring are exempt; record the exemption in one line. Do not write hand-made mutation scripts. A surviving mutant that only changes the text of an exception message counts as equivalent without individual review. Investigate every other survivor: strengthen a test, or explain the contract gap or the equivalence. A hand-made mutant is allowed only for executable logic that mutmut cannot reach (for example module-level code), and the evidence must say why. Evidence is one line: command/scope, generated, killed, message-only survivors, other survivors and their resolution.
  **Scope (C-08, 2026-11-04):** typed staging errors (codes, paths, params, edit binding) are not mutated; they are covered by one test helper that always asserts the whole `(code, field_path, params, edit identity)`, one table case per check and a fuzz guard over the edit payload pointers. Where mutmut applies, mutate only the lines the slice changed (not whole functions), run once, and let the triage filter message-only survivors (including f-string and variable messages). A survivor on unreachable code is resolved by removing that code (P-13), not by writing a test that reaches it artificially.
  **Restriction (C-08 amended, 2026-12-10, developer decision):** mutmut is required only on changed functions in persistence-integrity logic (`storage/`, change-set and successor staging, notification outbox), safety logic and authority logic. Other logic (diagnostics, suggestions, presentation, panel adapters, health projection) is exempt: scenario tests plus C-09 (a) rows for every listed compound decision; record the exemption in one line. If the selected functions generate more than about 300 mutants, do not run them: extract the changed logic into a smaller function and mutate that, or apply C-09 (a) rows to the changed decisions. If mutmut cannot run for an environment reason (for example, tests that fail inside `mutants/` with no mutant active), record the reason in one line and apply C-09 (a); do not diagnose the environment inside the slice.

Within logic that requires the five techniques, if a technique has no applicable construct (for example, MC/DC when no compound decision exists), say so in one line. Do not silently omit a technique. Under C-09 (b) the mutmut line also covers MC/DC; no separate line is needed. The initial toolchain is recorded below; coverage thresholds and mutation score gates remain to be agreed with the developer; do not present an arbitrary threshold as approved policy. A green structural check is not proof of semantic behavior.

## V3 test environment

Python 3.14.5 is approved for the dedicated `.venv-v3` environment, aligned with
Home Assistant's current minimum of Python 3.14.2. Use `requirements-v3-dev.txt`
with hash checking and the dedicated `pytest-v3.ini`/`ruff-v3.toml`/`mypy-v3.ini` files.
The initial toolchain is pytest, pytest-asyncio, pytest-cov, Hypothesis, mutmut,
Ruff and mypy; pip-tools generates the pinned dependency file. See
`TEST_ENVIRONMENT.md` for exact versions, verification and reproduction commands.
Decision-table/boundary/MC/DC evidence is expressed through pytest cases mapped to
specified rules; coverage.py measures line/branch coverage and does not certify
MC/DC. Mutation testing uses mutmut only, under the C-05 rule above. Numerical
coverage/mutation thresholds remain undecided. The HA integration release and
its harness are selected at the HA-adapter phase, not inherited from V2's pins.

## Approved automatic commits — 2026-10-16

At the developer's explicit instruction, commit each completed and verified code block with its tests, evidence and handoff before reporting completion. This is standing authorization; do not ask again. Preserve unrelated changes. It does not authorize automatic push, merge or deployment. Do not commit unfinished or failing work as completed.

## Other Git rules — proposals pending developer review

- Use only `feat/v3-implementation` and short task branches from it for V3 code. Inspect `git status` before edits. Preserve unrelated local changes; do not reset, clean, or overwrite them.
- Keep commits scoped and reviewable, with English messages and DCO sign-off (`git commit -s`), consistent with `CONTRIBUTING.md`. Commit only after the slice and its context update are coherent. Never commit secrets, HA tokens, observability dumps, runtime databases, or generated caches.
- Do not merge, rebase onto an updated source, push, or open a PR as an implicit part of an implementation task. Do so when explicitly requested, after reporting the exact branch, diff, and test evidence. Never copy uncommitted planning specs into this branch as an opaque bulk change; coordinate a reviewed spec commit or a bounded, traceable sync when needed.

## Deploy and live tests — proposal pending developer review

- Default verification is local and isolated. V3 must not use the existing V2 production or shared development instance for deployment or mutation. Set up a distinct V3 HA test instance/config and data directory before any live V3 test.
- Before deployment, identify the exact target, version/commit, data path, expected effect, rollback method, and completed local checks. Obtain explicit authorization for that target as the final step unless the user has already authorized it in the session. The V2 deploy script is absent from this worktree; agree a V3 target and deployment mechanism before deployment.
- A live test records its target and result; a local unit test is never described as live evidence. A successful deployment is not evidence that a scenario passed.

## Decisions still requiring implementation design

The package boundary, SQLite engine, serialized writer, specified atomic transaction units and WAL/FULL starting design are approved. Concrete schema, queue/worker implementation, checkpoint cadence, scheduler/clock adapter, HA lifecycle adapter remain implementation design work. The first shared payload/codec
slice uses approved rfc8785 0.1.4 and private mapping/tuple deep freezing; see
`testing/PAYLOAD_CONTRACT.md` for verified scope and evidence. The initial test environment/toolchain is recorded above. Implement Layer 0's approved overflow and progressive recovery contracts. As checked on 2026-10-14 at `15ccdcd`, the planning map has 96 CA4 issues and none open. The approved numeric payload domain is incorporated into Layer 1 via CA4-96; see `NUMERIC_DOMAIN_HANDOFF.md` for verification. See `IMPLEMENTATION_READINESS.md` for the scoped audit and distinguish first-contract-slice prerequisites from later storage, integration and deployment work. No new tool, numerical test threshold, Git or deployment policy is approved by this note.
