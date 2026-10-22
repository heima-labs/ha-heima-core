# A4 recovery cycle intake composition — 2026-10-22

Planning `0ca57a3` Layer 0 §7.1/§13 and Layer 2 §§2.5/3. The new
`RecoveryCycleOwner` combines the pushed set, fresh availability intake,
matched checkpoint first reads and the CA4-152 episode owner. Layer 2/HA
must supply the declared boolean power Sensor's off→on-during-downtime
evidence explicitly; Layer 0 does not infer it from arbitrary projection
fields. A committed generation cutover replaces the set and first-read
baseline, retaining an already confirmed episode.

The test initially failed at import because the composition owner did not
exist. First-read count assertions also failed before the new O(1) count
properties existed. A second regression failed in the prior pure power rule:
it discarded declared off→on evidence during startup, contrary to CA4-152.
The pure snapshot and O(1) count entry points now share one rule.

| Declared power Sensor | Startup complete | Evidence | Outcome |
|---|---|---|---|
| no | no | 50% unread/affected baseline | Stay startup; defer pattern decision |
| no | yes | 50% baselined unavailable/different | Mint episode; power or degraded by precedence |
| no | yes | below 50% | No power episode |
| yes | either | reported off→on | Mint episode, including during startup |
| yes | yes | no off→on, even with changed baselines | No pattern fallback |
| either | either | prior event already consumed | No repeat episode |

Boundary tests cover 59/60 seconds with a silent baselined member, exact
half of two baselines, no matched baseline, all fresh at one second, and
generation replacement. A foreign member or a transition from a non-power
member is rejected before it can mint an episode. The power/declared-role,
startup-complete/pattern and exact-threshold conditions are independently
varied for MC/DC. Hypothesis generates 2–20-member sets with fewer than
half affected and asserts no episode. Five selected mutations were killed:
ignoring the declared power role, changing `>=` to `>`, dropping the
declared transition, repeating that transition and omitting a silent
baselined member.

Focused: 26 passed. Full V3: 3,193 passed with `PYTHONHASHSEED=3145` and
`--hypothesis-seed=3145`. Mypy passed 121 sources. Ruff lint/format and
`git diff --check` passed. This is pure local behavior; no full C1 producer,
HA intake, cycle-barrier view or live device test is claimed.
