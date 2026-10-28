# C1 canonical Actuator cycle ingress

Owner: planning `c9a4dd8a`, Layer 0 §3.5, §5.1.1 and §5.1.1.1; Layer 2 §6.1.

`ActuatorObservationCycleIngress` connects the process-local normalizer to
the existing exact channel-state/manual-event cycle owner. First available
reports establish a baseline at the cycle barrier; exact duplicate snapshots
are suppressed; changed snapshots receive a coordinator-assigned ingress
instant and enter the owner's state/event path. Availability loss clears the
observation epoch only after the unavailable state is forwarded. Errors block
the ingress and require the enclosing cycle to abort. The normalizer survives
cycle boundaries within one staged generation; this ingress object belongs to
one lease.

The caller still owns HA state freshness, frozen core facet extraction,
authenticated direct-command or approved physical-control proof, and gap
reporting. This slice does not claim those boundaries or live HA testing.

## Five methods

- **Decision table:** baseline → state/no edge; duplicate → no fact; changed
  manual → state plus event; changed unknown → state only; unavailable → state
  and epoch reset; future/unknown-channel/missing-actor/nonmanual-actor and
  invalid-actor inputs → reject and block. Tests exercise these cases directly
  or through the existing cycle-owner manual/physical cases.
- **Boundary values:** first versus second identical versus first changed
  snapshot; report before barrier floored to the last accepted barrier instant;
  report after barrier rejected; unavailable then first valid report is a new
  initial assertion, not a manual edge.
- **MC/DC:** for `user_actor is not None and type(user_actor) is not UserActor`,
  absent and valid actors pass the ingress type gate while a present invalid
  actor fails; independent origin/actor combinations are checked by the owner
  and manual bridge. The constructor's coordinator/lease type disjunction
  has no semantic branch beyond rejecting either invalid dependency type.
- **Property based:** seeded Hypothesis Boolean report sequences (1–8 reports,
  12 examples, shrinking enabled) assert exactly one baseline plus one state
  per adjacent physical change and no manual event for unknown origins.
- **Mutation testing:** isolated temporary source/test copy, script
  `tests/v3/mutation_actuator_observation_cycle_ingress.py`; four selected
  mutants killed (duplicate treated as baseline, lost instant floor, missing
  gap epoch reset, ignored blocked state). No selected survivor.

## Verification

- Focused tests: 12 passed, seed 3145 (last added actor-type case); full V3
  suite before that test-only addition: 4,618 passed, seed 3145.
- Ruff lint/format and mypy on 255 V3 source files passed after source edits;
  final format/diff check is rerun at commit.
- No live HA test, planning edit, push or merge.
