# A4 Recovery bootstrap composition — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.1–7.4.1 and Layer 2 §2.5. `compose_recovery_bootstrap` consumes the one read-only durable trace and a validated C1 Recovery generation handoff. It stages the cycle, target, checkpoint, confirmation and generation-cutover owners against the same observation set. Critical baselines are reconstructed only for an exact set identity; a stale generation marks the checkpoint dirty for replacement. Restored target snapshots are kept only for active channels with matching policy and execution fingerprint. Pre-restart confirmation records are loaded as audit data but never become current-run open requests or ingress declarations. The caller must durably invalidate old open requests before accepting replacement requests.

Five-method evidence:

- **Decision table:** matching critical set keeps its baseline and clean checkpoint; stale set rejects the baseline and marks the checkpoint dirty. Matching channel fingerprint keeps the target; changed fingerprint removes it. Prior-run open confirmation remains in the audit view but is absent from current-run open requests.
- **Boundary values:** empty critical projection, one restored target, one old open request, one matching critical projection, and a generation-id change with the same member tuple.
- **MC/DC:** fingerprint match independently controls target retention; critical set identity independently controls checkpoint dirtiness; prior-run identity independently controls request actionability.
- **Property based:** the existing seeded SQL target and critical-checkpoint roundtrip properties cover durable shape and canonical identity; focused bootstrap tests cover cross-partition owner composition.
- **Mutation testing:** four isolated mutants skip target filtering, omit prior-request loading, force a write for a matching checkpoint, or trust a stale critical generation; all are killed.

The test suite and static-check totals are in the working-context checkpoint. The active manifest commit, Layer-5 proposal producer and Layer-6 delivery still require composition.

## Durable prior-run invalidation addendum — 2026-10-22

The composed bootstrap owners now expose `invalidate_prior_requests`. It closes every prior-run open request through the serialized immediate checkpoint path, returning one `closed` occurrence per durable transition. A failed write leaves the exact pending transition owned by the confirmation owner; the next call retries it before moving to the next old request. The cadence retains committed occurrences until its consumer acknowledges them. No old request is added to ingress.

Five-method evidence:

- **Decision table:** zero prior opens yields no write; one prior open yields one invalidation; two yields two; failure on the first retains pending state and retry completes both; repeated call after completion yields no new occurrence.
- **Boundary values:** two distinct old channels, one injected failed transaction, one exact retry, and a second call after all requests are closed.
- **MC/DC:** pending-transition presence independently selects retry versus creation; an invalidation write failure blocks progress while a successful write advances the loop.
- **Property based:** the existing seeded request-owner and SQL transition tests exercise duplicate and replay behavior; the new ordered integration test verifies cross-owner restart sequencing.
- **Mutation testing:** selected mutants discard the pending retry or stop after the first old request; both are killed.

The active HA composition coordinator must call this method before admitting fresh recovery proposals. Layer-6 and Layer-8 consumers still need to take and acknowledge the retained occurrences.
