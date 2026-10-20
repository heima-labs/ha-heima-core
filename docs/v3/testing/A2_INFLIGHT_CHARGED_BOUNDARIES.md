# A2 charged boundaries in the in-flight eviction owner

Implementation worktree: `feat/v3-implementation`, based on `8a53091`.
Planning worktree: clean at `4b70938`; its change since `f4a5155` affects audit records only. Layer 0 §§4.2, 4.4 and 4.6 and the retry queue dependency remain authoritative.

`InFlightEvictionOwner` now admits each original prepared cycle boundary into the shared queue, leases through it, and requires the exact leased boundary in the atomic SQL batch. Overflow may evict a boundary only under global loss. The owner checks that the global interval covers cycle intake through marker completion and resolves that original continuity obligation as `loss_declared` only on a matched follow-up receipt. A successful old write still resolves its marker as written, even if the queue evicted it while the worker ran. The attempted and later cohorts retain separate marker and loss accounting.

The existing SQLite scenarios were adjusted for the charged marker bytes and for `pending_orders` now containing boundary positions. They cover absent and exact predecessor probes, uncertain follow-up receipts, multi-cycle pressure and late admissions. The global overflow case checks the original marker's eviction, continuity outcome and durable SQL rows; the multi-cycle case checks SQL marker rows against the accounted written marker obligations. The owner mutation runner has two new boundary mutants and updated targets; all 32 selected mutants were killed.

Verification: `pytest -q -c pytest-v3.ini tests/v3 --hypothesis-seed=3145`: 2,852 passed. Mypy: 80 source files, no issues. Ruff lint and format, and `git diff --check`: passed.

Next: bound repeated unresolved exact-predecessor proof-chain memory. A2 remains open. No push or merge.
