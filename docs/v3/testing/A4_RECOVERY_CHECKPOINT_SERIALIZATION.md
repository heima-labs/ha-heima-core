# A4 Recovery checkpoint serialization — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§7.3/7.4.1. The 60-second recurrence now serializes its periodic write with immediate return-to-normal and confirmation checkpoint calls through one async lock. An immediate normal write waits for an active tick and writes the latest staged observations. A failed periodic write is retried exactly before a new immediate write. A failed confirmation write remains owned by `RecoveryConfirmationCheckpointOwner`; neither a later tick nor a normal write may bypass that owner, since only its matched settlement publishes the request/occurrence. The confirmation path waits behind an active tick and returns the occurrence only after matched durable success. This boundary must be used by the eventual active HA caller; direct dispatch to the checkpoint owner remains a lower-level port.

Five-method evidence:

- **Decision table:** clean tick no write; dirty tick one write; active tick plus immediate normal/confirmation serializes two writes; failed periodic plus immediate normal retries exact old snapshot then writes current; failed confirmation plus tick/normal blocks; matched confirmation retry publishes once.
- **Boundary values:** 60-second first tick, two overlapping ticks, immediate at the following second, one injected failed write, one retry, and multiple coalesced pre-tick updates.
- **MC/DC:** failed-pending and confirmation-pending independently change retry ownership: no failure uses a new write; failed periodic retries from the cadence; failed confirmation blocks cadence and retries via confirmation owner. The active write lock is independently tested by holding the worker for each immediate mode.
- **Property based:** existing 8-example Hypothesis list property verifies that pre-tick changes coalesce to the final snapshot; seed 3145.
- **Mutation testing:** isolated-copy `mutation_recovery_checkpoint_serialization.py` killed 4/4 selected mutations: tick retries confirmation directly, immediate normal skips prior retry, immediate normal retries a failed confirmation, and confirmation skips the shared lock.

The new immediate-normal regression test failed against the prior code because the method did not exist. Focused recurrence and confirmation tests: 8 passed before the final retry test; full V3 after it: 3,273 passed with a session-local Hypothesis no-deadline profile for known SQLite timing variability. Ruff lint/format, mypy 133 sources and diff check passed. Cancellation after a durable confirmation settlement can still prevent the calling Layer-6 producer from observing the returned occurrence; active delivery composition must own this handoff before A4 is complete. No active HA evaluator is wired yet.

## Orderly-close addendum

The cadence now stops accepting new immediate writes on close, waits for its periodic drain, then acquires the shared write lock to drain an already active immediate normal or confirmation write before the SQLite host closes. A regression test failed against the prior `aclose` because it returned while the immediate worker attempt was active. Focused recurrence tests: 9 passed. The mutation runner now kills 6/6 selected mutants, including omitted immediate drain and acceptance after close. Full V3: 3,274 passed using the same session-local no-deadline profile; Ruff lint/format, mypy 133 sources and diff check passed.

## Committed occurrence retention addendum — 2026-10-22

The HA cadence now retains each settled confirmation occurrence and optional approved-dispatch token by operation id before returning to its caller. It does so in both the normal and cancelled-wait paths. The caller can inspect the pending committed items and acknowledge an operation only after it has handed both parts to their respective consumers. A failed checkpoint retains nothing. This protects the same-process handoff when cancellation arrives while the SQLite worker is completing.

Five-method evidence:

- **Decision table:** successful normal wait retains and returns; cancelled wait after worker commit retains then raises cancellation; failed checkpoint retains nothing; acknowledgment removes only a known operation id.
- **Boundary values:** one held in-flight worker, one cancellation before release, one committed opened occurrence, repeated acknowledgment, and one failed write followed by successful retry.
- **MC/DC:** write success and caller cancellation independently change return behavior while retention remains true on commit; the failed-write branch leaves retention false.
- **Property based:** the existing seeded pre-tick coalescing property exercises the shared cadence while the new cancellation race is controlled with a worker barrier for deterministic ordering.
- **Mutation testing:** selected mutations remove retention from either the cancelled or normal path; both are killed by the regression tests.

The cancellation regression failed against the prior cadence because it had no retained handoff. The retained map is process-local; startup replay from the durable audit and the Layer-6/Layer-8 consumers still need composition before A4 is complete. Full-suite and mutation totals are recorded in the working-context checkpoint.
