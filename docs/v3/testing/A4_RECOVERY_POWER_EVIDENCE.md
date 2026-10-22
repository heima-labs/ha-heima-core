# A4 CA4-151 power evidence — 2026-10-22

Planning `718d16b`, Layer 0 §7.1/§13, Layer 2 §2.5 and CA4-151. This
one-time post-start assessment accepts only the pushed, frozen
`RecoveryObservationSet` and members with checkpoint baselines. With a
declared power-evidence Sensor, only its supplied off-to-on downtime signal
can establish power evidence. Without one, at least half of baselined
members must be unavailable or changed at their first read. No baseline
means no pattern evidence. The upstream intake owner must supply the
first-read comparison; the episode id and full cycle state still need an A4
owner.

Five-method evidence: the decision table covers before/after startup,
declared Sensor present/absent, transition true/false, baseline count zero,
and below/at the 50% pattern limit. Boundary examples include 0/0, 1/0–1,
4/1–2 and 100/49–50. The startup gate, declared-Sensor gate and half-count
gate each independently change the result in paired tests. Hypothesis checks
that adding affected baselined members cannot remove an established pattern.
Three selected mutants were killed: bypass startup, allow pattern fallback
with a declared Sensor, and change the threshold from `>=` to `>`.

Focused tests: 10 passed. Full V3 suite: 3,150 passed with
`PYTHONHASHSEED=3145`. Mypy passed 115 source files; Ruff lint/format and
`git diff --check` passed. This is local evidence, not live HA evidence.
