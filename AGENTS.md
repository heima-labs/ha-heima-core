# V3 implementation worktree

This worktree is for implementing Heima V3 on branch `feat/v3-implementation`. It is separate from the V2 runtime and from the V3 specification worktree. Do not treat the V2 code as the V3 contract.

## Read at the start of every task or resumed session

Read these files in full; together they are the session bootstrap. Do not read the archive as bootstrap.

1. `docs/v3/WORKING_CONTEXT.md`: verified state, current slice, next action, open decisions.
2. `docs/v3/IMPLEMENTATION_DECISIONS.md`: approved implementation decisions still in force.
3. `docs/v3/CODE_RULES.md` and `docs/v3/DEVELOPMENT_POLICY.md`. The code rules and the five-method testing rules, as amended by proportional rigor (P-14, 2026-10-28), are approved. The developer also requires a commit after every completed, verified code block (2026-10-16); commit its tests/evidence/handoff together without asking again. Other Git and deployment rules remain proposals pending review.
4. In `../ha-heima-component-v3-planning` (read only; check its Git status and HEAD each session): `AGENTS.md`, `docs/specs/v3/spec_workflow.md` and, once per session for the big picture, the architecture map `docs/specs/v3/architecture_overview_defined_layers.md` (read it whole). The map is orientation only: where it disagrees with a layer spec, the spec wins. `docs/v3_architecture_recap.md` is historical; do not read it.
5. For the behavior being implemented: look up its contract ids in `docs/specs/v3/contract_registry.json` and read each owning section (`owner` + `heading`) **in full**. Then read in full the sections of the direct `depends_on` contracts whose behavior the task consumes. Go deeper into the dependency closure only when a direct dependency's behavior is in question. If a needed rule is in no mapped section, read the owning layer section and say so in the working context. Layer 0–8 specs are authoritative; the backlog records decisions and issue status.
6. If planning HEAD is newer than the last reconciled CA4 in `docs/v3/CA4_RECONCILIATION.md`, reconcile the new CA4 issues first.

`docs/v3/DEVELOPMENT_PLAN.md` holds phases and acceptance criteria; read the section for the current phase. `docs/v3/archive/` holds the full history up to 2026-10-27; read it only to answer a specific historical question.

The V3-planning section of this checkout's `CLAUDE.md` predates the authoritative Layer 0–6 specs and describes historical drafts. Use the current planning worktree for V3 decisions; retain `CLAUDE.md` and `CONTRIBUTING.md` only for applicable repository conventions.

Before acting, compare this worktree's Git status with the context file. If they disagree, inspect the files and report the mismatch rather than assuming the context is current. Keep implementation design choices distinguishable from approved specification decisions. Do not invent definitive behavior for an open CA4 issue. Do not write a mechanism without a consumer in the same slice (P-13), and do not add internal runtime type guards (P-12). When a task ends or is interrupted, update `docs/v3/WORKING_CONTEXT.md` following its "How to update" rules: overwrite the current state in place (never append dated checkpoint sections), keep it under ~200 lines, and put per-slice detail in the slice's evidence record. Record changed files, tests and results, unresolved decisions, and the exact next action. Move a newly approved implementation decision to `docs/v3/IMPLEMENTATION_DECISIONS.md` and update `docs/v3/CA4_RECONCILIATION.md` when a CA4 row changes. Keep it concise and factual; do not claim a test ran when it did not.

Follow approved rules and the current user instruction. Do not treat a proposed Git/deployment rule as approved merely because it appears in `DEVELOPMENT_POLICY.md`. Do not deploy, publish, or merge as a side effect of a coding task without the required authorization.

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
