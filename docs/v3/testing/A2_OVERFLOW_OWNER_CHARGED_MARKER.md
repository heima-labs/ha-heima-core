# A2 overflow owner with charged cycle marker — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `969d4a3`, with
`L0-RETRY-QUEUE` and observation-coverage dependencies. `OverflowCycleOwner`
now prepares and admits its completed marker to the shared queue. A retained
marker and its retained facts are leased into one atomic SQLite cycle batch.
If exceptional global overflow discards the marker, the owner writes the
global loss declaration without falsely writing a successful cycle marker,
and resolves the original continuity obligation as lost only on its matched
receipt. The queue accounts for its canonical bytes throughout.

The overflow index now keeps a boundary's cycle intake instant for append
ordering and invalidation, while its loss extent can end at the later marker
completion instant. This matters when a global epoch is already open in the
same cycle: the completion time must not masquerade as a second cycle instant.

Five-method evidence:

- **Decision table:** a retained marker joins the fact/marker transaction;
  an oversized marker produces a loss-only transaction; an ordinary event
  overflow keeps the boundary; a failed write leaves the lease pending; an
  exact retry settles it once.
- **Boundary values:** capacity at the global reserve loses the marker;
  capacity enlarged by its exact canonical bytes retains it; loss starts at
  cycle intake and ends at marker completion; no facts remain when the
  current cycle marker is discarded.
- **MC/DC:** retained/lost marker outcomes, stream/global loss markers,
  matched/failed receipts and independent audit rejection are exercised by
  separate owner tests.
- **Property-based:** generated 1–30 byte baseline assertions and 2–6
  accepted fact ordinals retain the accounting invariants after marker
  admission and overflow.
- **Mutation:** 14 selected owner mutants, 13 overflow-planner mutants and
  four canonical marker mutants were killed. The new owner mutants attempt
  to write a discarded marker and report its loss as written.

Full V3: 2,850 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint/format and diff check passed. No live HA or
process-kill test ran. This is the single-cycle overflow owner. Other owners
still need to admit and settle their markers through the shared queue, and
repeated unresolved predecessor-chain memory remains to be bounded.
