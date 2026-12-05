# I2d3c — Writer retry and periodic continuity

A failed fact batch or clock-gap boundary retains its original queue/accounting
intent. The I2d3c owner retried it before any new HA intake; failed global
closure retries the exact epoch. The scheduler requests a retry after five
seconds without blocking intake or the HA loop. The system 60-second recurrence
now shares the active owner's writer lock, compares the clock and writes a
watermark only after a committed complete intake from the active generation,
with no unresolved batch or blocked producer owner. The comparison runs in
the serialized task so it cannot insert an independent obligation halfway
through a cycle batch.

FIX-CYCLE-CONTINUE (2026-12-05) supersedes the retry-before-intake choice above:
later cycles continue, and each end-of-cycle attempt writes the whole sealed
backlog in one transaction after pending gap and global-closure writes.

Focused tests cover two consecutive clock-boundary failures, fact-batch
failure, exact global-closure retry, periodic watermark advancement without
an invented fact, and fail-closed producer accounting. The V3 suite passed:
4,523 tests. Ruff check/format, mypy on 280 sources and diff check passed.
Test-only-reachable modules: 70 → 70.

Mutmut on the changed retry, closure and periodic decision functions tested
157 mutants: 91 killed, 64 survived, 2 timed out. The originally surviving
producer-accounting guard mutations and a false-success retry were killed by
focused assertions. Remaining survivors are cancellation re-wait branches,
log/diagnostic text, private state flags with no additional active consumer,
and equivalent internal ID spellings. Cancellation settlement is covered by
the existing interrupted-wait integration test; mutmut's call selection did
not include that test for those individual mutants. The two timeouts are
repeated await/cancellation mutations. Progressive baseline seeds and
source-age expiry remain I2d3d; complete history is not certified here.
