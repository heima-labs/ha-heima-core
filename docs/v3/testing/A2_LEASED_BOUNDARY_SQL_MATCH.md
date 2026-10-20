# A2 leased cycle-boundary SQL match — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `969d4a3`,
with `L0-RETRY-QUEUE` dependencies. The latest planning commit added review
findings but did not edit the owning normative sections. A queue batch now
rejects a leased continuity marker unless its exact marker object occurs in
the scheduled cycle batch or in a committed predecessor that the transaction
proves exact. This prevents a queue lease from being acknowledged on the
strength of unrelated or equal-copy cycle rows.

Five-method evidence:

- **Decision table:** matching marker writes in one transaction; omitted and
  equal-copy markers reject; an earlier marker is accepted only through an
  exact committed predecessor.
- **Boundary values:** a cycle with zero facts and one marker; two marker-only
  cycles with an earlier durable predecessor.
- **MC/DC:** scheduled-marker and predecessor-marker alternatives are tested
  independently; omission exercises both false.
- **Property-based:** existing generated predecessor-chain tests vary 2–12
  cycles and check exact/absent proof. This slice adds deterministic real
  SQLite marker identity cases because object identity is the new decision.
- **Mutation:** 20 selected compositor mutants were killed, including the
  new skipped-boundary guard mutant.

Full V3: 2,849 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint/format and diff check passed. No live HA or
process-kill test ran. Existing owners still create cycle markers outside
the charged queue; the next block must admit them and settle each original
accounting obligation with the matched SQL receipt.
