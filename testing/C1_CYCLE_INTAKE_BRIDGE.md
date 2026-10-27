# C1 cycle-bound intake and history handoff

Planning source: read-only `b74eb49b`, Layer 0 §4.4. The bridge now invokes
`collect_active_intake` with the active lease's cycle id and
`runner.capture_after_intake(lease)`, establishes `InProcessContinuity` only
from its complete evidence, and freezes history only at the same already
captured barrier. It passes exactly declared state/event streams into the
continuity snapshot. The trusted caller still owns actual HA freshness,
exhaustive gap reporting, buffer serialization and durable settlement.

## Decision table and five techniques

| Intake / handoff | Result |
| --- | --- |
| Complete healthy read, including `available=False` | Capture and anchor |
| Source health fails after reads | No capture or anchor |
| Foreign generation | No continuity anchor |
| Evidence from another cycle | Reject history freeze |
| Reported process gap | Frozen history fails closed |

- **Decision table:** all rows above are tested.
- **Boundary values:** empty staged inventory and one/two sensor bindings;
  available and unavailable reads; first and subsequent lease.
- **MC/DC:** independent before/after health, generation, cycle identity and
  exact-stream checks are exercised with valid and invalid counterparts.
- **Property based:** seeded unique binding lists from zero to five prove
  the complete inventory anchors the exact active lease.
- **Mutation testing:** removing the continuity anchor, bypassing the
  same-cycle check and dropping the exact stream set were each killed in
  isolated copies.

The agent's test initially exposed an incorrect test fixture that returned
a new staged inventory object on every read; it now pins one inventory as
the active adapter must. Eight focused bridge tests and 4,416 full V3 tests
passed with seed 3145. Ruff lint/format, mypy 236 sources and diff check
passed. No live HA test, planning edit, push or merge.
