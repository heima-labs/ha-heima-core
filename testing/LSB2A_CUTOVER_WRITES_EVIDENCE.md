# LSb-2a cutover writes and initial presence

- A successor Sensor replacement changes `correlation_group`. The first swap cycle writes the same-value Sensor fact once with its new source fingerprint and the same-value dependent Fusion fact once with its retained fingerprint. The next cycle writes neither.
- A successor Actuator replacement changes `hold_duration`. The first swap cycle reasserts its unchanged channel fact once; the next cycle does not.
- With no tracked resident, the first owner cycle writes `presence.household` unavailable through `layer2.presence_household.untracked`, with actor `heima` and the cycle correlation id. An ordinary later cycle and a same-producer swap add no presence fact. A new owner on the same runtime writes it once again.
- The presence claim has a state-buffer horizon, baseline key, and loss-stream binding. Queue-loss recovery can reassert its baseline seed.
- Removed the unused pre-CA4-165 builder and its isolated test. Existing first-cycle count assertions now include presence.

One C-08 run selected `FusionCycleOwner.run`, `HAActiveCycle._swap_composition`, `ActiveCycleExecutionOwner._fusion_phase` and `_run_once_locked`: 408 killed, 123 survived. Triage matched 40 survivors to changed-line text; several matches are repeated lines elsewhere in those methods. The actionable survivors prompted tests for explicit same-fingerprint Fusion reassertion, pending deadlines, unchanged Actuator channels, coincident Actuator edges, force-set forwarding, and swap diagnostics. Manual checks confirmed these tests fail against mutants that remove Fusion force assertion, omit force-set forwarding, force an unchanged Actuator on an unrelated swap, double-write a coincident edge, and suppress the swap diagnostic. No second mutation run was made, per C-08.

Full V3 gates: 5,283 passed; Ruff format/check, mypy (309 files), economy and diff check passed. No CA4 id applies to this slice.
