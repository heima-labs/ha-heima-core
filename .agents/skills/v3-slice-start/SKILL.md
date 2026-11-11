---
name: v3-slice-start
description: Resume Heima V3 implementation at the start of a session or after a context compaction, before any work on a slice. Reads only the current part of docs/v3/WORKING_CONTEXT.md, compares it with Git, checks the planning worktree HEAD, and reports the slice, next action and mismatches.
---

# V3 slice start

Apply the authority rules in `AGENTS.md` ("Resume bootstrap and contract reading"). This
skill is the procedure. Read by range only (at most about 150 lines per read).

## Steps

1. Read the head of the context file up to the end of the `Current slice` section:
   ```bash
   end=$(rg -n '^## Previous slice' docs/v3/WORKING_CONTEXT.md | head -1 | cut -d: -f1)
   sed -n "1,$((${end:-80} - 1))p" docs/v3/WORKING_CONTEXT.md
   ```
   This gives `Verified state`, `Current slice`, the `Spec digest` and the next action.
   Read `## Relevant decisions and limits` only if the slice needs it.
2. Compare the context with Git:
   ```bash
   git status --short
   git log --oneline -5
   ```
   If they disagree (uncommitted files that the context does not name, or a commit that the
   context does not record), inspect the files and report the mismatch. Do not assume the
   context is current.
3. Check the planning worktree:
   ```bash
   git -C ../ha-heima-component-v3-planning rev-parse --short HEAD
   git -C ../ha-heima-component-v3-planning status --short
   ```
   Compare the HEAD with the planning HEAD recorded in the header of `WORKING_CONTEXT.md`
   (`rg -m1 -o 'HEAD .[0-9a-f]+.' docs/v3/WORKING_CONTEXT.md`). If it changed,
   read `docs/v3/CA4_RECONCILIATION.md` and the planning commits since the recorded HEAD
   (`git -C ../ha-heima-component-v3-planning log --oneline <recorded>..HEAD`).
4. Once per phase, or when they changed since the last slice (`git log -1 -- <file>`), read
   `docs/v3/IMPLEMENTATION_DECISIONS.md`, `docs/v3/CODE_RULES.md`,
   `docs/v3/DEVELOPMENT_POLICY.md`, and the planning architecture map. Read only the current
   phase section of `docs/v3/DEVELOPMENT_PLAN.md` (find it with `rg -n '^#'`).
5. Use the `Spec digest` for contract rules. Reread a spec subsection only when a question is
   about it. If the slice needs a rule that the digest does not have, look it up in the
   planning `docs/specs/v3/contract_registry.json` and add it to the digest.
6. Apply the "Model selection before a V3 slice" rule in `AGENTS.md` to the task prompt and
   current slice context. Report Luna High or Sol Medium and the decisive reason. If the current
   VS Code chat uses the other model, request `/model` and `/reasoning` before implementation;
   resume without repeating these bootstrap steps after the switch. Do not ask the developer
   to classify the task or use a subagent for classification.
7. Report in at most 5 lines: slice and status, exact next action, mismatches, open spec
   questions, planning HEAD change, and model recommendation.

## Anti-Patterns

- Printing `WORKING_CONTEXT.md` and the plan in one command, or reading `docs/v3/archive/`.
- Starting a second slice, or reviewing earlier commits, in the same session.
- Treating a `Current slice` claim as verified when Git disagrees.
- Exploring alternatives when the spec does not decide a point. Record the question in
  `WORKING_CONTEXT.md` and end the session.
