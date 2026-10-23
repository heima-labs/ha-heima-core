# B1 Sensor fact admission boundary — 2026-10-23

Contract: planning `0ca57a3`, Layer 1 §§3–4, Layer 2 §§2.5/3.1–3.3 and Layer 0 §4.2. `HASensorAdmission` matches one staged Sensor to a bound fixed-source state producer by fact type, Location, Layer-2 owner, source kind and Sensor id. It checks the pinned active generation before the HA read, applies the B1 assessment, hands the semantic value and prescribed availability/confidence to `StateAcceptanceCoordinator`, and synchronously forwards each accepted changed transition. A failure at any step blocks this owner so the enclosing cycle must abort. It does not grant producer inventory, durable settlement or gap-closure proof.

The assessment correction unwraps `PreparedPayload` before fact construction. The regression first failed because the resulting `HouseFact.value` would otherwise be the staging envelope instead of the Sensor's boolean semantic value.

Five-method evidence:

- **Decision table:** matching active Sensor plus changed reading → one source-stamped fact and inline forward; unchanged reading → no append; unavailable reading → fact with `available=False` and no confidence; wrong Sensor source or stale generation → reject before HA read; forward error → block subsequent admission.
- **Boundaries:** first and second append ordinal, repeated identical reading, unavailable first reading, changed source after the first read and a generation swap before any read.
- **MC/DC:** fact type, Location, owner, source kind and Sensor id are independent constructor guards; tests explicitly exercise the matching path and mismatched id. Availability independently changes confidence while source/claim stay fixed. A failed forwarding callback independently changes the blocked state.
- **Property based:** seeded sequences of `on`/`off` readings forward exactly the changed transitions in allocator order.
- **Mutation:** six selected admission mutants and the new assessment envelope mutant are killed. They cover source identity, early generation check, diagnostic handoff, availability, inline forwarding, blocked retry and semantic value unwrapping.

The forwarding callback is a required synchronous port. D1 must bind it to the accepted buffer and queue owner and refuse a complete cycle if this owner is blocked. On 2026-10-23 the isolated HA 2026.6.3 lab logged `HEIMA_V3_LAB_SENSOR_FACT_PASS`: one real State became a source-stamped `HouseFact` through this bridge. That probe used an ephemeral candidate generation; a validated active composed manifest remains a C3 gate.
