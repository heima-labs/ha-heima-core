# A4 Layer-0/1 cycle lease — 2026-10-22

Planning `23d3e9d`, Layer 0 §§3.5, 4.1, 4.4 and the A4 development-plan
boundary. `Layer01CycleRunner` obtains one cycle tick from `TimingClock`,
opens a pinned `StateAcceptanceCoordinator` context and freezes the current
previous-cycle view. It exposes the allocator's input barrier only through
an explicit after-intake step. Final state inventory is validated before
allocator completion, then the prior view is sealed. An aborted or failed
cycle publishes neither a new prior view nor a durable coverage claim.
Changing the state generation or previous-key declarations during the lease
blocks completion. The returned `CompletedCycleBoundary` is only an allocator
position: real HA intake, all-producer completeness, forwarding, durable
settlement and gap closure belong to later B1/C3/D1 wiring.

Decision table: active lease + complete final inventory + captured barrier +
unchanged generation → completed boundary and new prior view; missing final
inventory or barrier → still open; changed state generation or declarations
→ no seal; abort → old prior view and reusable runner. Empty cycles have
ordinal zero. Temporal boundaries include same-wall successive cycles and
a forward wall correction; the latter produces an unacknowledged clock-gap
intent. There is no compound Boolean decision newly introduced by this
runner for MC/DC; the previous snapshot activation's two-condition gate was
covered in the prior block. A Hypothesis property checks strict cycle
instants and empty prior views for generated runs. Three targeted mutants
were killed: ignoring a declaration swap, omitting the prior seal and leaving
an aborted allocator open.

Focused runner plus prior view: 19 passed. Full V3 suite: 3,042 passed with
`PYTHONHASHSEED=3145`. Mypy: 105 V3 source files. Ruff lint/format and
`git diff --check` passed. No HA/live or process-kill test ran here.
