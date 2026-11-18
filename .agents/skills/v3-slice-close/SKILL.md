---
name: v3-slice-close
description: Close a Heima V3 implementation slice, or record an interrupted one. Checks the diff against the slice scope, updates docs/v3/WORKING_CONTEXT.md by its update rules, records evidence and decisions, commits with sign-off, and ends the session. Use when a slice is done, blocked by a spec gap, or interrupted.
---

# V3 slice close

## 1. Align the diff with the slice scope

Run `git diff --stat` and `git status --short`. Check:

1. The diff solves the slice goal stated in the prompt or in `DEVELOPMENT_PLAN.md`.
2. No file or function outside the declared scope changed. If one changed, either revert it or
   state why it was necessary in the commit message.
3. Tests and evidence cover the behaviors and CA4 scenarios of the slice, not only "the command
   ran". Name any behavior without a test.
4. No temporary code remains (debug log lines, probes, skipped tests).
5. Public Home Assistant contracts (ids, entities, configuration, states, attributes,
   services/actions, diagnostics, persisted schemas) changed only where the slice requires it.

## 2. Run the gates

Use the `v3-slice-gates` skill. Do not continue with a failing blocking gate unless you are
recording an interrupted or blocked slice; then state the failure in the context.

## 3. Update `docs/v3/WORKING_CONTEXT.md` (update rules)

- Overwrite the current state in place. Never append dated checkpoint sections.
- Keep the file under about 200 lines. Per-slice detail goes in the commit message (C-06).
- `Verified state` and `Current slice` record: changed files, tests and results (counts),
  gate results, unresolved decisions, open spec questions, and the exact next action.
- Keep the `Spec digest` (at most about 15 lines) current for the next slice.
- Record the planning HEAD you checked.
- Write only facts. Do not claim a test ran when it did not.

Also:

- Move a newly approved implementation decision to `docs/v3/IMPLEMENTATION_DECISIONS.md`.
  Keep implementation design choices distinguishable from approved specification decisions.
- Update `docs/v3/CA4_RECONCILIATION.md` when a CA4 row changes.
- For a spec gap: record the question in `Current slice` and end the session.

## 4. Commit

- One focused commit with the code, tests and the updated handoff.
- Evidence (C-06, `docs/v3/DEVELOPMENT_POLICY.md`): the commit message states the tests run,
  results, the mutmut line and the gates that did not run. Write a separate evidence file in
  `testing/` only for a limitation, a non-obvious equivalence, an accepted risk or a decision
  the developer needs to see; keep it under about 40 lines.
- Stage files by name. Preserve unrelated changes (for example untracked
  `docs/assets/heima-avatar-kit/`). Never use `git add -A` or `git add .`.
- `git commit -s` (DCO sign-off). Give one-line reasons for uncovered CA4 scenarios in the
  message.
- Do not commit unfinished or failing work as complete. Do not push, merge or deploy.

## 5. End the session

Report the commit hash, the gate results and the next action in at most 5 lines. The next
slice starts in a new session with `v3-slice-start`.

## Anti-Patterns

- Appending a new dated section instead of overwriting `Current slice`.
- Reporting completion before the commit exists.
- Starting the next slice in the same session.
