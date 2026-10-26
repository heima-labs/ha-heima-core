# C1 Layer-3 live feature history requirements

Planning authority: read-only `b74eb49b`, Layer 3 §4.2 and Layer 0 §4.1.
This block derives one staged `HistoryViewRequirement` per causal aggregate
or sequence feature in a `runtime_resolvable` SampleBinding shape. An as-of
feature reads the frozen current state and declares no window. Historical
sample construction and the cycle-barrier frozen view remain separate.

## Decision table and boundaries

| Usage | Feature | Effective retained horizon | Result |
| --- | --- | --- | --- |
| `analysis_only` | Any | Any | No live requirement |
| `runtime_resolvable` | As-of state | Any | No window requirement |
| `runtime_resolvable` | State sequence/aggregate | At least feature window | Exact state timeline |
| `runtime_resolvable` | Event sequence/aggregate | At least feature window | Exact event occurrences |
| `runtime_resolvable` | Windowed | Shorter or absent | Reject at staging |

Requirement ids are deterministic SHA-256 identities of canonical
`[binding_id, version, feature_name]`, with a Layer-3 namespace. They stay
stable on repeated staging and change with the binding version. A producer
owner change between feature and history staging is rejected.

## Five techniques

- **Decision tables:** usage/feature/retention combinations above.
- **Boundary value analysis:** retained horizon one second below versus equal
  to a 60-second request, and generated exact positive horizon boundaries.
- **MC/DC:** usage toggles while all other declarations stay fixed; as-of
  versus windowed feature toggles while usage stays live; state versus event
  source toggles while window and retention stay equal; owner changes while
  location and horizon stay fixed.
- **Property-based testing:** Hypothesis generates positive horizons from 1
  through 3600 seconds and verifies both exact streams stage at equality.
- **Mutation testing:** two temporary edits, restored after each run, removed
  the analysis-only gate and the staged-owner consistency check. Each was
  detected by one focused test failure.

Focused tests passed 7/7 with seed 3145. The primary checkpoint records full
V3 and static gates.
