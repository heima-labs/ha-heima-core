# A2 lost continuity-boundary accounting — 2026-10-20

Owning contract: planning Layer 0 §§4.4 and 4.6 at `969d4a3`, via
`L0-RETRY-QUEUE` and `L0-OBSERVATION-COVERAGE`. Exceptional global overflow
may discard an individual continuity boundary, but its loss must be durable
before the observation barrier treats the item as accounted. The inventory
now permits a continuity obligation to settle as `loss_declared`, while a
loss-declaration obligation itself still requires a written receipt.

Five-method evidence:

- **Decision table:** fact/audit/continuity may be written or have loss
  declared; a loss declaration cannot resolve itself as lost.
- **Boundary values:** one discarded continuity item and one distinct loss
  declaration, with pending status before the matched durable receipt and
  accounted status after it. Orderly drain remains disqualified by the loss.
- **MC/DC:** the independent `kind == loss` and `outcome == loss_declared`
  conditions are exercised by the allowed continuity loss, allowed written
  loss marker and rejected loss-of-loss cases.
- **Property-based:** existing generated accounting inventory tests vary up
  to twelve fact/audit outcomes and retain the general range invariants.
  The new continuity rule has a deterministic real SQLite receipt test.
- **Mutation:** the selected mutant restoring the old continuity prohibition
  was killed by that SQLite test.

Full V3: 2,850 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint/format and diff check passed. No live HA or
process-kill test ran. This inventory cannot prove the SQL callback truly
wrote the global loss marker; the owner must compose and verify that write
before settling the lost boundary. A2 remains open.
