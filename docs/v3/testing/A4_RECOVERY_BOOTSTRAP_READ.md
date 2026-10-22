# A4 Recovery bootstrap read — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1–7.4.1 and §13. After the durable process opening, the HA startup runtime reads the critical checkpoint, recovery target partition and confirmation audit in one read-only SQLite worker transaction. The resulting frozen `RecoveryBootstrapSnapshot` is an untrusted staging input. The caller must match its critical checkpoint to the validated active `RecoveryObservationSet`, filter targets against resolved Actuator semantics and invalidate pre-restart open confirmations before any new request becomes actionable. The read does not activate requests or restore a command.

Five-method evidence:

- **Decision table:** fresh database returns no critical checkpoint and empty target/confirmation tuples; populated database returns all three partitions; repeated read returns the same durable trace.
- **Boundary values:** empty startup, one critical member, one target and one prior-run open request.
- **MC/DC:** independent selected mutations suppress each of the three reads while the others remain; the populated integration test detects each omission.
- **Property based:** the existing seeded SQL checkpoint and target roundtrip properties cover serialization; this integration test covers the single worker transaction and startup boundary.
- **Mutation testing:** the HA startup mutation runner includes separate omissions of critical, target and confirmation reads; totals are recorded in the working context.

The active composed-generation activation and Layer-6 replay consumer remain separate work. This method only supplies the durable input required by those owners.
