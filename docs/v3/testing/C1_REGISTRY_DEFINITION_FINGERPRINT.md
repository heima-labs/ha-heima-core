# C1 Layer-2 full definition fingerprint — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5 and Layer 0 §4.7. A validated
registry candidate now retains a canonical JSON audit projection and its
SHA-256. It includes every declared field, including display metadata, and
resolved Person/Sensor/Fusion/Actuator execution fingerprints so core
binding or derived producer changes enter the layer definition record.
Frozen sets and maps are ordered canonically; read-only HA presentation
snapshots are excluded. The execution fingerprints remain separate for
impact classification. This projection is not yet a persisted/reloadable
layer-generation record or a composed manifest.

## Five-method evidence

- **Decision table:** display-only Sensor edit changes the full fingerprint
  while preserving execution fingerprints; changing only a live HA area name
  does not; tracked versus untracked Person source changes resolved core
  producers and the full fingerprint; reordered quorum weights do not.
- **Boundary values:** empty candidate, zero versus one tracked resident,
  zero through five HA Person sources, and one versus two quorum weights.
- **MC/DC:** invalid definitions with valid candidate and valid definitions
  with invalid candidate independently reject the two-input validation;
  both valid succeed. The serializer's collection branches are type choices,
  with no additional compound Boolean decision.
- **Property-based:** generated HA Person source counts 0–5 preserve the
  fingerprint under snapshot order reversal; Hypothesis examples shrink.
- **Mutation testing:** omitting declared definitions, resolved Fusion
  fingerprints or canonical map ordering each failed focused tests. Probes
  disabled and purged bytecode.

Focused registry tests: 19 passed. Full V3 suite: 3,654 passed with seed
3145 and no-deadline Hypothesis profile; two benign pytest rewrite warnings.
Ruff lint/format, mypy for 176 source files and diff check passed. No live
HA or durable composed-generation test was run.
