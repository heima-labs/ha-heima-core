# I2d3b — Recover an open global epoch after restart

Startup reads and validates the sole durable open global epoch and the maximum
committed/invalidation cycle ID in the same worker transaction as the active
manifest. The active bounded queue starts with that acknowledged loss marker
and keeps its original epoch ID for extensions or exact closure. Its first
fresh post-restart intake closes that epoch; a subsequent overflow opens a
different epoch with a larger cycle ID. A process interruption still closes
only after its own fresh durable intake.

Verification: 4,518 V3 tests passed; Ruff check/format, mypy on 280 sources
and diff check passed. Mutmut on the durable epoch reader and cycle-ID floor:
56 tested, 54 killed, 2 message-only survivors. Focused SQLite tests distinguish
the loss instant from invalidation and check both sources of the cycle floor.
Test-only-reachable modules: 70 → 70.

The active writer retry, periodic watermark and per-key baseline reassertion
remain I2d3c. The restart test does not certify complete history.
