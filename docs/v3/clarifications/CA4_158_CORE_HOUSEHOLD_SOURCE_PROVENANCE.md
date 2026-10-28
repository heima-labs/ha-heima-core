# CA4-158 core household FactSource provenance — resolved by CA4-165

Planning commit `e5695446` fixes the three producer sources in Layer 2
§2.8.1 and §2.9. The untracked-presence stand-in is `system` with its
`core_producer_id` and no route; guest stay and planned absence are `analyzer`
with their core producer IDs and a digest of active contributing sources.
The execution fingerprint is the configuration fingerprint; `actor_type` is
`heima`. Runtime provenance is still pending composed C1 activation.

The original question below is retained as the record of the gap.

Layer 2 §2.4 and CA4-158 define stable `core_producer_id`, implementation
version and execution fingerprint for `presence.household` with no tracked
residents, `household.guest_stay` and `household.planned_absence`. Layer 0 §5
defines the `FactSource` vocabulary. The specs do not bind these three
non-Sensor/non-Fusion producers to a concrete `FactSource.kind`, `source_id`,
`source_type`, `actor_type` or route policy. Their values enter durable fact
provenance and write-on-change, so the implementation cannot choose these
fields silently. The existing zero-tracked-presence unit test supplies a
synthetic `system` source to exercise activation, but it is not a normative
producer registration.

**Question:** What exact `FactSource` fields should the composed Layer-2 owner
assign to each of the three core household producers? In particular, should
calendar/panel-derived guest stay and planned absence use `analyzer` or
`system`, and should `source_id` equal the CA4-158 `core_producer_id`?

No rejected choice in `IMPLEMENTATION_DECISIONS.md` settles this source
contract. Sensor, Fusion and Actuator channel registration work continues
independently. Planning remains read only.
