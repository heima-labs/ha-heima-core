# C1 CA4-159 system.health exact event declaration

Planning authority: read-only `b74eb49b`, Layer 0 §4 and Layer 6
`system.health` owner. The composed registry candidate now always declares
`(system.health, casa, layer6.system_health)`, independent of Room and
Actuator configuration. Layer-3 exact event slots can resolve it only at
`casa`. This is producer inventory, not a live health event append path.

## Five techniques

- **Decision table:** an empty candidate and an Actuator candidate both
  include the casa declaration; a `system.health` slot at `casa` resolves,
  while the same type at a registered room rejects.
- **Boundary value analysis:** zero Actuators versus one channel; casa versus
  a room; one room whose id changes without moving the health producer.
- **MC/DC:** candidate Actuator presence varies while the health declaration
  remains required; slot Location varies with fact type fixed, isolating the
  exact-key condition.
- **Property-based testing:** Hypothesis generates 20 room ids and checks
  the health declaration stays at casa with the same owner.
- **Mutation testing:** temporary omission of the declaration and relocation
  to a room each failed three focused assertions; both edits were restored.

The two updated regression assertions failed before the candidate change.
Focused registry candidate tests passed 21/21 with seed 3145. Full V3/static
gates are recorded in the implementation checkpoint.
