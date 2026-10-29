# I2b — Actuator channel in the active HA cycle

The active HA cycle now reads the I1 light's frozen core channel binding before
its input barrier. `HAActuatorChannelReader`, the process-local edge normalizer,
`ActuatorObservationCycleOwner`, and the same state buffer/queue/SQLite batch as
Sensor facts produce the channel-state stream. The `binary_state_v1` /
`ha_binary_v1` core extractor admits only `on`/`off` and projects one bounded
boolean `power` facet. An HA state change alone has origin `unknown` and emits
no manual-control event. An Actuator with zero channels remains a valid staged
inventory member and creates no manual stream.

Focused behavior tests cover an initial light state, an identical report, an
`off→on` edge, unavailability, recovery baseline, unchanged CA4-166 source
identity, and absence of a forged manual-control fact. A regression places an
observation-only Actuator before a bound one and proves it cannot hide a
missing manual event declaration. The I2a motion tests now observe the same
cycle's initial Actuator fact.

Isolated HA V3 smoke on port 18823: after restarting only
`heima-v3-lab-homeassistant-1`, the existing I1 manifest persisted
`actuator.channel_state.65cde5d347150b1767a9ddf5647f53c6f44af4196d575ec6a926f658d9a0defc`
for `lab_light/on_off`, `origin=initial`, `observed_facets.power="false"`,
with `FactSource.kind=system` and `source_id=layer0.channel_observation`.
There were no new Heima errors in the HA startup log. The live light change
remains for I2e acceptance; the focused test exercises it through the same
production owner. No lab token was used.

Verification: full V3 suite 4,509 passed; Ruff check/format on changed files
and mypy on 280 sources passed. Mutmut on `HAActiveCycle.run_once`,
`extract_binary_light_state`, and `ActuatorObservationCycleOwner.__init__`:
236 generated/tested, 221 killed, 10 message-only survivors, 3 equivalent
survivors, 2 deferred contract-gap survivors. The equivalent survivors alter
only diagnostic logger framing, widen the bound for a fixed boolean facet
without changing its output, or initialize an internal truthy/falsy flag to
`None`. The two deferred mutants remove the continuity sink for failed
manual-event forwarding; no verified manual-origin producer is installed in
I2b, so that branch is unreachable in production until I4. I4 must test
manual forwarding failure before enabling that ingress. The new regression
killed the non-equivalent `continue→break` mutant for a channel-less Actuator.

Test-only-reachable modules (`scripts/v3_code_economy.py`): 92 → 84.
