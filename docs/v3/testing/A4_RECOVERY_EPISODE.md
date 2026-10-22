# A4 Recovery episode state owner — 2026-10-22

Authoritative planning `0ca57a3`, Layer 0 §7.1/§13, CA4-151/152. This
block composes the existing O(1) availability result with an explicit
power-evidence event and retains one episode ID. It is a pure runtime owner;
the Layer-2 generation producer, power-evidence intake source, cycle barrier,
checkpoint targets and confirmation owner remain separate work.

The test was run first and failed at import because the owner did not exist.
After implementation, the focused suite passed.

| Startup | Degraded | New power evidence | Prior episode | Visible state / episode |
|---|---|---|---|---|
| yes | either | yes | none | `startup_recovery`; mint and retain ID |
| no | yes | yes | none | `degraded_recovery`; mint and retain ID |
| no | yes | no | open | `degraded_recovery`; same ID |
| no | no | yes | none | `power_recovery`; mint ID |
| no | no | no | power/degraded | `recovery_settling`; same ID |
| no | no | no | settling | `normal` only after 120 stable seconds; eligible until one completed evaluation |
| no | no | no | none | availability result; no episode to complete |

Boundary values: the reused availability rule covers first-read/60-second,
degraded set-size and 119/120-second limits. This block tests power evidence
at startup, at the 60-second degraded boundary, 119/120-second settling,
repeated evidence and a second episode after the first completion. The state and
ID are separate: a degraded state can carry the power episode, and leaving
degraded never shows that same episode as `power_recovery` again. A normal-state
episode remains eligible if evaluation is interrupted; `complete_reconciliation`
consumes only the matching ID after a full current evaluation completes.

MC/DC pairs in the composed decisions: startup vs completed first reads
changes the visible state with power evidence held true; degraded vs below
threshold changes it with power evidence true; power evidence false/true
changes episode creation with startup/degraded held fixed; normal vs settling
changes completion eligibility with the episode held fixed; first vs repeated
completion changes the result with normal state held fixed. Hypothesis varies
set size and unavailable count at the degraded threshold and asserts that
degraded precedence never erases the minted episode. Five selected mutations
were killed: lost startup ID, power-over-degraded, return to power after
degraded, early completion and repeated completion. The completion regression
first failed against the earlier claim-based owner, which had no acknowledgement
boundary for an interrupted evaluation.

Focused: 8 passed. Full V3: 3,183 passed with `PYTHONHASHSEED=3145` and
`--hypothesis-seed=3145`. Mypy: 120 sources passed. Ruff lint and format
passed on the V3 source/test trees. `git diff --check` passed. These are local
tests, not HA lifecycle or live-device evidence.
