# C1 Person-derived producer candidate — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §2.8.1, §3 and acceptance (CA4-120,
CA4-140). The implementation derives one casa occupancy evidence Sensor per
classified Person from a frozen HA source snapshot. The HA registry id is the
stable Sensor/fact suffix; the current `person.*` entity id is only its read
binding. The generated household Fusion reads tracked residents only. The
zero-tracked case reserves the `presence.household` state claim with no Fusion
rule; generation activation must still emit its one unavailable fact and
diagnostic in a later integration block. This candidate does not activate a
generation or perform HA I/O.

## Five-method evidence

- **Decision table:** `home` is true; `not_home` and arbitrary zone strings are
  false; `unknown`/`unavailable` and non-string inputs are unavailable. A
  tracked resident contributes to household presence; a guest and untracked
  resident do not. A missing or duplicate HA source rejects staging. Tests:
  `test_person_state_interpretation.py` and `test_person_producers.py`.
- **Boundary values:** zero/one/multiple tracked residents; tracker counts
  below/at/above zero, including bool and float; empty, dotted and malformed
  registry/entity ids; no Person classifications. The zero case creates no
  illegal empty Fusion rule and still reserves its claim.
- **MC/DC:** role and tracker membership independently change selection using
  tracked resident, tracked guest and untracked resident cases. Input type and
  exact HA availability tokens independently change state availability.
  Namespace ownership is exercised with admin `person` evidence, an admin
  identity tracker in casa evidence, generic Person interpretation, and an
  admin household claim/rule.
- **Property-based:** generated arbitrary zone names always decode as away;
  for 1–20 tracked residents, the quorum availability floor equals the full
  count. Seed 3145, shrinkable Hypothesis strategies.
- **Mutation testing:** temporary source substitutions, with bytecode disabled
  and purged before/after each probe: removing the `unavailable` HA state
  exception, removing tracked resident selection, and removing zero-tracked
  claim reservation. The focused tests killed all three (1, 3 and 1 failures).

Focused Person tests: 29 passed. Full V3 suite after all changes: 3,585
passed, seed 3145, two benign pytest rewrite warnings. Ruff lint and mypy
checked 169 source files; format check passed for the new/changed standalone
files, and `git diff --check` passed. The previous Fusion staging module
already had unformatted lines outside this slice; new lines were formatted
manually.
Planning remained clean and read only.
