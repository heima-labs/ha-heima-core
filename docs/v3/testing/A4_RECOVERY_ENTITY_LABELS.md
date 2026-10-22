# A4 Recovery entity labels — 2026-10-22

Planning `718d16b`, Layer 0 §7.2 and CA4-151. This pure rule labels an
already established difference from a checkpoint: `power_restore_candidate`
only when a caller separately knows that the new state plausibly matches
power-on/reset behavior; otherwise `unknown_during_downtime`. A matching
state receives no difference label even if reset behavior is known. The
label does not establish a power episode, offline manual action or hold.
Layer 2/C1 must supply the known-behavior match; a missing/unusable baseline
is handled as unknown by the checkpoint consumer, not fabricated as a
detected difference here.

Five-method evidence: the four-row Boolean decision table covers same vs
different and known match false vs true. The Boolean edges are the relevant
boundaries and independently change the output where applicable (MC/DC).
Hypothesis checks that every candidate label requires both predicates and
that an unchanged state never receives a label. Two selected mutants target
the difference gate and known-reset gate.

Focused tests: 6 passed. Full V3 suite: 3,167 passed with
`PYTHONHASHSEED=3145`; two selected mutants killed; mypy passed 118
sources, Ruff lint/format and `git diff --check` passed. These are local
tests, not HA evidence.
