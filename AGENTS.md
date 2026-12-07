# V3 implementation worktree

This worktree is for implementing Heima V3 on branch `feat/v3-implementation`. It is separate from the V2 runtime and from the V3 specification worktree. Do not treat the V2 code as the V3 contract.

## Resume bootstrap and contract reading

At the start of a resumed session, load the `v3-slice-start` skill (`.agents/skills/`); it is the procedure for this section. Read `docs/v3/WORKING_CONTEXT.md`, Git status and diff, and the code being changed. Read `docs/v3/IMPLEMENTATION_DECISIONS.md`, `docs/v3/CODE_RULES.md`, `docs/v3/DEVELOPMENT_POLICY.md`, and the planning architecture map once per phase or when changed. Check the planning worktree HEAD and status; read `docs/v3/CA4_RECONCILIATION.md` only when that HEAD changes. The map gives orientation; layer specs govern behavior. Do not read the archive as bootstrap.

For implemented behavior, look up contract ids in the planning worktree's `docs/specs/v3/contract_registry.json` and read the owning sections and direct dependencies that define the behavior. Planning commit `6726a51d` re-anchored large Layer-5 contracts to subsections. When an owning section is over about 15 KB, list its subsection headings and read only the subsections that define the behavior. Go deeper into dependencies only when their behavior is in question. Keep a `Spec digest` of references and key rules, at most about 15 lines, in the Current slice of `docs/v3/WORKING_CONTEXT.md` and use it on resume. If a needed rule is unmapped, record that fact there.

`docs/v3/DEVELOPMENT_PLAN.md` holds phases and acceptance criteria; read the section for the current phase. `docs/v3/archive/` holds the full history up to 2026-10-27 and the per-slice mutant reports (`archive/mutants/`, superseded by C-06); read it only to answer a specific historical question.

The V3-planning section of this checkout's `CLAUDE.md` predates the authoritative Layer 0–6 specs and describes historical drafts. Use the current planning worktree for V3 decisions; retain `CLAUDE.md` and `CONTRIBUTING.md` only for applicable repository conventions.

Before acting, compare this worktree's Git status with the context file. If they disagree, inspect the files and report the mismatch rather than assuming the context is current. Keep implementation design choices distinguishable from approved specification decisions. Do not invent definitive behavior for an open CA4 issue. Do not write a mechanism without a consumer in the same slice (P-13), and do not add internal runtime type guards (P-12). When a task ends or is interrupted, load the `v3-slice-close` skill and update `docs/v3/WORKING_CONTEXT.md` following its update rules: overwrite the current state in place (never append dated checkpoint sections), keep it under ~200 lines, and put per-slice detail in the slice's evidence record. Record changed files, tests and results, unresolved decisions, and the exact next action. Move a newly approved implementation decision to `docs/v3/IMPLEMENTATION_DECISIONS.md` and update `docs/v3/CA4_RECONCILIATION.md` when a CA4 row changes. Keep it concise and factual; do not claim a test ran when it did not.

For large code or test files, use `rg` and line ranges; never read `adapters/ha/active_cycle.py` or `test_active_cycle.py` whole. Update Current slice notes before a likely long step.

Follow approved rules and the current user instruction. Do not treat a proposed Git/deployment rule as approved merely because it appears in `DEVELOPMENT_POLICY.md`. Do not deploy, publish, or merge as a side effect of a coding task without the required authorization.

## Session token economy (approved 2026-11-03)

Every request re-sends the whole session context, including all earlier tool output; on
2026-11-03 a fresh session reached 78k tokens in its first 11 requests and 140k median over 320
requests. Therefore:

1. **One slice per session.** A prompt names one approved slice. Do not combine it with reviews
   of earlier commits. After the slice's commit, end the session; the next slice starts in a new
   chat from `WORKING_CONTEXT.md`.
2. **Read by range.** Locate with `rg -n`, then read at most about 150 lines with `sed -n`. Never
   print a whole spec section, a whole source file over about 300 lines, or a whole document such
   as `WORKING_CONTEXT.md` plus the plan in one command. Use the Spec digest instead of rereading
   specs; reread only the subsection a question is about.
3. **Keep outputs small.** Run focused tests with `-q` and show only failures and the summary;
   filter mutmut, lint and diff output to what is acted on.
4. **Stop on a spec gap.** Record the question in `WORKING_CONTEXT.md` and end the session
   instead of exploring alternatives; resume in a new chat after the developer answers.
5. **Work done by Claude, not Codex:** reviews of earlier commits, answers to spec questions and
   CA4 drafting, and mechanical repository-wide edits (formatting, renaming, test-site refactors).
6. **Economy never removes a correctness step.** Still read the code being changed, its callers
   and its tests (principle 1), and still run every gate; save tokens on *how* you read and
   report, not on *whether*:
   - Do not reread a file you just edited, and do not reprint a diff you already know; use
     `git diff --stat` to confirm scope.
   - Gates: load the `v3-slice-gates` skill and run `bash scripts/v3_gates.sh <CA4 ids of the
     slice>` (full suite, Ruff format/check, mypy on `custom_components/heima/v3`,
     `scripts/v3_code_economy.py --check`, `git diff --check`, spec coverage). On failure rerun
     only the failing ids with `--tb=short`.
   - Spec coverage (CA4-185): tests cite scenarios with `@pytest.mark.spec("CA4-<n>/S<k>")`.
     Each uncovered scenario needs a one-line reason in the commit message. Informational for S1
     and S2, a gate from S3 on (`--coverage-gate`).
   - mutmut: only where C-08 in `docs/v3/DEVELOPMENT_POLICY.md` applies; load the `v3-mutmut`
     skill for the recipe (R1c/R1d).
   - Live lab: redirect `lab_session` runs to a file and print one summary line per case;
     grep container logs by pattern with `cut -c1-200`, never dump them.
   - Diagnose a live defect with one temporary targeted log line rather than broad code
     reading; remove it before the commit and confirm with `git diff --stat`.

7. **No shortcut past a contract.** Never derive a public contract (codes, paths, ids, origins)
   from free text such as exception messages or logs. If a slice turns out larger than its
   prompt implies (for example many more call sites), stop, record the measured size in
   `WORKING_CONTEXT.md` and end the session instead of narrowing the solution.
   Count size as distinct behaviors, not files or registries (approved 2026-11-05): registering
   a key, stream or binding in an existing family (buffer horizons, baseline keys, loss-stream
   bindings, ports, subscriptions) follows that family's pattern, belongs to the behavior that
   needs it, and is not a reason to stop.
8. **Wait for long commands; do not poll them (approved 2026-12-07).** Each poll is a full
   request that sends the whole context again. On 2026-12-07, polls with `write_stdin` used 17.7%
   of all V3 input tokens (2,097 requests; 1,235 polls used `yield_time_ms: 1000`), mostly on
   gates and mutmut. Therefore:
   - Run `v3_gates.sh`, the full suite and mutmut with a wait that covers their expected run time
     in one call.
   - If the command is still running, poll with `yield_time_ms` of 30000 or more. Never poll at
     1000–10000 ms.
   - Do not poll to show progress. Read the output only when the command ends.

## Model selection before a V3 slice (approved 2026-11-11)

Classify the task from its prompt and the current slice context before implementation; do not
ask the developer to judge its complexity. Recommend **GPT-6 Luna High** only when the acceptance
behavior is settled, the change is bounded to one behavior, and direct tests can verify it without
durable-history or cross-layer invariants. Recommend **GPT-6 Sol Medium** when the task involves
persisted roots or generations, transactions, authority or consent, consistency across layers,
an unresolved specification question, or a failure whose cause is not yet localized. When the
evidence is insufficient to classify a task as Luna, recommend Sol. I6g-r is a Sol example because
repeated remove/re-add must preserve append-only generation history.

At `v3-slice-start`, state the recommendation and its decisive reason in one line. If the current
chat uses the other model, stop before editing and ask the developer to switch this VS Code chat
with `/model` and `/reasoning`; then continue the same slice without repeating the bootstrap.
If a Sol criterion appears during a Luna task, give a short state handoff and request the switch
before continuing. A skill cannot switch the main chat's model. Do not spawn a subagent or run
the task twice merely to choose a model. An explicit developer model choice takes precedence.

## Mandatory development principles

**Codex must not optimize for producing code. It must optimize for preserving contracts.** Contracts include specified behavior, invariants, state semantics, configuration, compatibility, unique IDs, entity semantics, services/actions, attributes, state transitions, and assumptions used by other modules. Apply the detailed [code rules](docs/v3/CODE_RULES.md) alongside the [testing policy](docs/v3/DEVELOPMENT_POLICY.md).

1. Understand current behavior before editing: read the file, callers, consumers, state paths, existing tests, and downstream effects.
2. Treat specifications and documented invariants as authoritative; surface ambiguity, omissions, or contradictions instead of silently inventing behavior.
3. Keep Home Assistant framework objects and operations at adapters; domain logic must depend on explicit domain inputs.
4. Prefer pure, deterministic functions for domain calculations and decisions.
5. Make state, configuration, clocks, caches, and dependencies explicit; avoid mutable globals and hidden singletons.
6. Prefer strong domain types over generic dictionaries, free-form strings, and `Any`, while respecting types expressly defined by the V3 contracts.
7. Separate mechanism from policy; give each domain rule one authoritative source.
8. Require behavioral tests for every behavioral change; for each bug fix, first demonstrate a regression test that fails on the prior code for the expected reason.
9. Test contracts, boundaries, invariants, errors, and state transitions without copying production logic into test oracles; apply the five test-design techniques where the testing policy's proportional-rigor rule (P-14) requires them.
10. Keep patches focused; do not mix unrelated refactors with features or fixes.
11. Before completion, inspect the diff, run formatting, linting, type checking and relevant tests, and report any validation that could not run.
12. Never change public Home Assistant contracts accidentally; review identifiers, entities, configuration, states, attributes, services/actions, diagnostics, and persisted schemas explicitly.

## Approved automatic commit rule (2026-10-16)

After completing and verifying each code block, create its focused commit, including relevant tests, evidence and updated handoff, before reporting completion. Do not leave a completed block uncommitted or ask for commit authorization again. Preserve unrelated changes. Do not commit unfinished or failing work as complete. Push, merge and deployment are separate actions requiring their own authorization. Every commit carries a DCO sign-off (`git commit -s`, approved 2026-10-27).
