# A4 Recovery bootstrap composition — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1–7.4.1 and Layer 2 §2.5. `compose_recovery_bootstrap` consumes the one read-only durable trace and a validated C1 Recovery generation handoff. It stages the cycle, target, checkpoint, confirmation and generation-cutover owners against the same observation set. Critical baselines are reconstructed only for an exact set identity; a stale generation marks the checkpoint dirty for replacement. Restored target snapshots are kept only for active channels with matching policy and execution fingerprint. Pre-restart confirmation records are loaded as audit data but never become current-run open requests or ingress declarations. The caller must durably invalidate old open requests before accepting replacement requests.

Five-method evidence:

- **Decision table:** matching critical set keeps its baseline and clean checkpoint; stale set rejects the baseline and marks the checkpoint dirty. Matching channel fingerprint keeps the target; changed fingerprint removes it. Prior-run open confirmation remains in the audit view but is absent from current-run open requests.
- **Boundary values:** empty critical projection, one restored target, one old open request, one matching critical projection, and a generation-id change with the same member tuple.
- **MC/DC:** fingerprint match independently controls target retention; critical set identity independently controls checkpoint dirtiness; prior-run identity independently controls request actionability.
- **Property based:** the existing seeded SQL target and critical-checkpoint roundtrip properties cover durable shape and canonical identity; focused bootstrap tests cover cross-partition owner composition.
- **Mutation testing:** four isolated mutants skip target filtering, omit prior-request loading, force a write for a matching checkpoint, or trust a stale critical generation; all are killed.

The test suite and static-check totals are in the working-context checkpoint. The active manifest commit, confirmation invalidation write, Layer-5 proposal producer and Layer-6 delivery still require composition.
