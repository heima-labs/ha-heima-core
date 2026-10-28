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

## Actuator channel observation provenance — resolved by CA4-166

Planning commit `433bc9f4` fixes the channel-state source in Layer 0
§5.1.1.1: `kind="system"`, `source_id="layer0.channel_observation"`,
`source_type=None`, `actor_type="heima"`, the Actuator execution semantic
fingerprint as `configuration_fingerprint`, and no route fingerprint. The
producing cycle supplies `correlation_id`. The source is constant across
manual, Heima-linked, external and initial observations. The value's `origin`
records the edge class; the separate manual-control event records a verified
manual edge. Neither changes the channel-state source.
The staged registration now uses this tuple. Its activation remains C1 work.

The original question below is retained as the record of the gap.

The staged channel registrations introduced in implementation commit `8359499f`
assign `FactSourceFingerprint("system", actuator_id,
"channel_observation", "heima", ...)`. Earlier channel-state commits
`b584a5e2` and `2a3145a6` establish the claim and projection, but do not
assign this source tuple. Layer 0 §5 defines the available kind and actor
vocabulary; §5.1.1.1 specifies the durable channel-state projection and
observation identity. Layer 2 §2.4 covers numeric and cardinality validation.
None of those sections or an approved implementation decision fixes the
channel observation's `kind`, `source_id`, `source_type` and `actor_type`.
The explicit `user_response`/`actuator_control` source in Layer 0 §5.1.1
belongs to the separate manual-control event, not the state projection.

**Question:** What exact four source fields and route policy should the
durable `actuator.channel_state.*` fact carry? Should the current staged
`system`/Actuator ID/`channel_observation`/`heima` tuple be approved, or
changed? The registration is only prepared; no active source assignment
should infer this answer.
