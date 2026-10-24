# C1 Sensor semantic fingerprint staging — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §§2.5 and 3. Every staged Sensor now
exposes a frozen execution semantic fingerprint. The projection includes its
fact identity and resolved coverage, read path, interpretation and normalized
calendar classifier, quantitative unit pair/conversion version, source-shape
and age gates, bounds, reliability, opening relation, and physical evidence
policy. Presentation name and HA device grouping are excluded. Recovery
observation membership is represented by the separate frozen
`RecoveryObservationSet`, so changing only that role does not reset Sensor
fact semantics. No active impact comparison is performed here.

## Five-method evidence

- **Decision table:** display/device/recovery-role edits preserve the hash;
  changed read path, mapping default, reliability, age gate, numeric bound,
  conversion version, calendar keyword meaning and Zone membership change it;
  maps reject mutation.
- **Boundary values:** no age gate versus 60 seconds; two-Room versus one-Room
  Zone; initial versus next conversion version; empty/default mapping behavior
  and one calendar category.
- **MC/DC:** the projection selects closed interpretation/read/location shapes
  through individual type/scope branches. No new compound Boolean decision is
  introduced; staging's existing compound validation decisions are unchanged.
- **Property-based:** 20 seeded generated exact-string mappings preserve the
  fingerprint under insertion-order reversal, with shrinkable examples.
- **Mutation testing:** suppressing conversion version, mapping default and
  resolved Zone coverage each failed its focused test. Probes disabled and
  purged bytecode.

Focused Sensor/registry tests: 44 passed. Full V3 suite: 3,628 passed with
seed 3145 and no-deadline Hypothesis profile; two benign pytest rewrite
warnings. Ruff lint/format, mypy for 173 source files and diff check passed.
No live HA test was run.
