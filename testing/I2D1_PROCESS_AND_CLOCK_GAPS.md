# I2d1 — Process closure and clock boundaries

The active HA owner includes every staged Actuator channel in the exact intake
membership, alongside Sensor reads. The core channel reader reports explicit
availability even when it cannot extract a state. Source health is checked
before and after the complete intake. The first complete barrier is retained
as an immutable closure request; only after that cycle's fact batch receives
its matched durable acknowledgement does the owner ask the startup gate to
close the process interruption. A failed closure keeps that same request for
retry and logs the pending metadata; it does not invent a later closure time.

The active clock now forwards classified discontinuities to the existing
`ClockGapOwner`. Its opening and closing boundaries are settled through the
shared writer before the affected cycle batch is dispatched. The owner blocks
on a failed boundary write, so it cannot silently continue with an
unaccounted gap.

Focused tests cover exact channel membership, closure with an unreadable
channel, a hard-crash-style restart that opens a new interruption and closes
only after a fresh intake, and durable clock boundary ordering. Verification:
4,514 V3 tests passed with `pytest -o asyncio_mode=auto`; Ruff on changed
files and mypy on 279 source files passed. Test-only-reachable modules:
73 → 73.

Remaining I2d work: durable overflow accounting, periodic clock/watermark
recurrence, and source-age expiry where a staged consumer declares it. The
existing first-start change-set schema has no source-age field.
