# C1 registry candidate composition — 2026-10-24

Contract: planning `0ca57a3`, Layer 2 §§2.3–2.9, Layer 0 §7.1. One
`stage_registry_candidate` call resolves Room, Zone, Topology, Person,
declared context, Sensor, Fusion, Actuator and the frozen Recovery handoff
from one set of definitions and HA snapshots. The two declared household
context claims are core-owned Fusion inputs. An invalid constituent rejects
the call; no active pointer or durable state changes here. Formula binding
still follows the existing validator contract pending the claim/unit decision.

## Five-method evidence

- **Decision table:** empty candidate reserves three core household claims;
  populated candidate includes Person, Sensor, Actuator and Recovery members;
  a Fusion consuming a declared context claim succeeds; admin Sensor/Fusion
  attempts to produce that claim and absent HA Person sources fail.
- **Boundary values:** zero versus one tracked resident changes the presence
  rule and initial unavailable handoff; zero versus one Recovery member is
  asserted. Generation id rejects empty input.
- **MC/DC:** for the Sensor/Fusion core-claim guard, the Sensor condition alone
  and the Fusion condition alone each reject while the other remains false;
  both false succeeds. The context claim identity check independently rejects
  type, fact type, location and owner through its validation path in Fusion
  staging tests.
- **Property-based:** generated resident counts 0–6 preserve the relation
  between Person Sensors, household Fusion and initial unavailable claim;
  shrinkable Hypothesis examples are included in the full seeded suite.
- **Mutation testing:** replacing the Fusion core-claim guard, suppressing the
  two context claims, and omitting Actuator Recovery channels each failed its
  focused test. Each probe disabled and purged Python bytecode.

Focused registry/Fusion tests: 27 passed. Full V3 suite: 3,617 passed with
seed 3145 and the session-local Hypothesis no-deadline profile; two benign
pytest rewrite warnings. Ruff lint, format check for the new standalone
files, mypy for 173 source files and `git diff --check` passed. The existing
Fusion test file has unrelated baseline formatting differences. No live HA
activation test was run.
