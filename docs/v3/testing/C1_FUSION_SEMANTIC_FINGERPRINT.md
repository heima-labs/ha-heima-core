# C1 Fusion semantic fingerprint staging — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §2.5 and §5.6, Layer 0 §4.7. A
staged Fusion candidate exposes one immutable execution semantic fingerprint
per rule, computed after inputs, spatial references, strategy and optional
Formula binding validate. The projection includes input and destination
coverage, policy, stability, Formula id/version/configuration and authorized
previous-cycle positions. Unordered strategies ignore input tuple order;
Precedence and Formula retain it. This metadata is not yet an impact record
or an active producer fingerprint.

## Five-method evidence

- **Decision table:** quorum input reorder preserves the hash; Precedence
  reorder changes it; quorum weight, stability, Zone coverage and Formula
  implementation version changes each alter it; the map is immutable.
- **Boundary values:** no dwell versus one-second dwell; Zone coverage of
  one versus two Rooms; a one-input Formula and one-input quorum stage.
- **MC/DC:** the new fingerprint projection has type branches and individual
  optional-field tests, but no compound Boolean decision. Staging's existing
  conjunctions are unchanged.
- **Property-based:** 20 seeded examples of positive quorum weights assert
  permutation invariance and sensitivity to a changed weight; Hypothesis
  shrinks failures.
- **Mutation testing:** omitting destination coverage, stability and Formula
  implementation version were each killed by focused tests. The coverage
  mutant initially survived a same-scope test; a room-to-Zone case now
  distinguishes the destination from input coverage. Probes disabled and
  purged bytecode.

Focused Fusion/registry tests: 31 passed. Full V3 suite: 3,623 passed with
seed 3145 and no-deadline Hypothesis profile; two benign pytest rewrite
warnings. Ruff lint, mypy for 173 source files and diff check passed.
Format check on the modified legacy Fusion files still reports baseline and
touched-file layout differences; those files were not reformatted wholesale.
No live HA test was run.
