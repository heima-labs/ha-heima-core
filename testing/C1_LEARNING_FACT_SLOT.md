# C1 Layer-3 FactSlot prerequisite — 2026-10-25

Planning `aa8ed5ba` was clean/read only. Layer 3 §4.2 defines exact `FactSlot(fact_type, where)` declarations and rejects unknown fact/location or a source with the wrong state/event persistence kind during `SampleBinding` staging. Layer 0's fact-emission contract (Layer 0 §4.1) gives each concrete fact type one owner/kind and each statically addressable state producer an exact `(fact_type, Location, owner_id)` claim. Layer 1 owns the value contract, which this prerequisite deliberately does not resolve.

`runtime/learning_fact_slot.py` now validates a concrete slot and resolves **state sources only** against a supplied `ComposedFactProducers` snapshot plus frozen room/zone inventories. It requires both a state-kind type claim and the exact static `(fact_type, Location, owner_id)` claim. It returns the owner for the future Layer-3 stager. Event type claims do not prove an exact event-producing Location, so event slots remain unresolved pending an owner-staged exact event-source inventory. This does not validate a `SampleBinding`, its value filters, family contract, retention or history requirements.

Regression first: the focused test failed at import before implementation. Decision table: exact state resolves; same type at another registered location rejects; nonexistent location rejects; event kind rejects; absent type rejects. Boundary checks cover an unclaimed state location, unknown room/zone/room-set member, and an absent concrete type. MC/DC for the room-membership conjunction: an unknown room rejects, a known room passes, and a casa slot with absent room id bypasses that gate. In the static-claim conjunction, exact versus wrong Location changes the result with type/owner fixed. An independent wrong-owner static claim cannot be produced by a valid `ComposedFactProducers` snapshot because composition enforces type ownership. A seeded Hypothesis property generates room identifiers and asserts that adding a room to the location inventory cannot invent its missing static producer claim. Three temporary source mutations skipped static identity, allowed event kind, and dropped room membership; all were killed by focused tests and restored.

Focused: 9 passed. Combined full V3 suite: 3,907 passed with Hypothesis seed
3145. Ruff lint/focused format, mypy 198 sources and `git diff --check`
passed. No live HA integration ran. Next Layer-3 slice: stage exact event-source
locations with their owner, then define/stage `SampleBinding` with the
registered learning-type validator, value-domain checks and Layer-0
retention/current-buffer requirements before exporting validated consumer
references to Layer 0 §4.7.

Addendum: the resolved state-slot result now rejects direct construction,
preserving its claim-validation boundary. A regression first demonstrated
that the prior constructor accepted an arbitrary owner. The corrected test
passed (10 focused FactSlot tests), and a temporary guard-removal mutation was
killed and restored. The combined V3 run passed 3,922 tests with Hypothesis
seed 3145, excluding the concurrently developed CA4-158 test module; Ruff,
focused format, mypy 200 sources and diff check passed.
