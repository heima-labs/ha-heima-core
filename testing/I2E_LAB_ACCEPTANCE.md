# I2e — isolated HA V3 acceptance

Run on 2026-10-30 in the isolated Home Assistant 2026.6.3 container bound to
port 18823. The active first-start generation is
`composed-5c8de1c40aaf50896e5624356836339953670d6ad253e82c4648e35553ca0800`.
The lab uses its existing virtual `input_boolean` motion and light sources.
The observed HA entities were `binary_sensor.heima_v3_motion` (binary_sensor domain)
and `light.heima_v3_light` (light domain), backed by those input booleans.

A temporary HA startup automation called `input_boolean.turn_on` for both
sources, waited five seconds, then called `input_boolean.turn_off` for both.
It was removed from `configuration.yaml` immediately after the edge run; the
tracked configuration has no diff. No access token was used or created.

SQLite inspection after the first restart showed durable motion facts with
values `False → True → False` and Actuator channel facts with observed power
`false → true → false`. The Actuator facts carry
`source_id=layer0.channel_observation` and `source_type=None` (CA4-166).
SQLite `cycle_facts_v1.fact_bytes` also records `actor_type=heima` and the
Actuator `configuration_fingerprint=1bc734140c2fb8922735d39f30439091cdbc080d2c34655450ede45eb84a1b5e`.
The process interruption that was open before this run closed at cycle 2,
with a complete two-binding intake receipt. The first run left nine fact
records and five cycle markers in the existing lab database.

With the temporary automation removed, a second container restart opened a
new process interruption and closed it at cycle 5 with another complete
two-binding intake receipt. The prior facts remained durable; the new initial
snapshot added the current motion and light states. The lab container remained
running on port 18823. No Heima exception appeared in the current startup log.

The final I2d3d code was verified with 4,526 passing V3 tests, mypy on 280
source files, Ruff on changed Python files, and a clean diff. I2e changes only
acceptance documentation. Test-only-reachable V3 modules: 70 before, 70 after.
