# A4 checkpoint clock floor and set cutover — 2026-10-22

Planning `718d16b`, Layer 0 §§3.5/7.1/7.3 and CA4-151. A critical
review found that `RecoveryCheckpointOwner` could retain an equal/older
checkpoint instant after a wall-clock regression, then retry it forever.
The regression test failed on the prior code before the fix. The owner now
keeps the last matched committed instant, including the durable instant
supplied at restart, and uses its canonical microsecond successor when a
dirty tick's observed time is not later. Failed attempts still retry their
original chosen instant. A nonexistent successor at the calendar maximum
fails before dispatch without clearing dirty state.

A second cutover case is covered: if a durable checkpoint exists but the
new pushed set has no matched committed entries, the owner starts dirty and
atomically replaces the old snapshot even when every new member is omitted.
The caller must supply the old durable checkpoint instant at restart; a
provided matched committed snapshot without that instant is rejected.

Decision table: clean tick → no I/O; dirty later tick → observed instant;
dirty equal/older tick → committed successor; no successor → reject;
durable old set with empty new set → replace. Boundary values include equal
time, +1 µs, +2 µs after restart and the maximum canonical instant.
The compound dirty and floor gates have paired tests isolating each
condition. The existing generated coalescing test exercises values staged
before dispatch. Five selected owner mutations cover dirty gate, failed
retry, clock floor, committed-time retention and changed-set admission.

Focused tests: 7 passed. Full V3 suite: 3,171 passed with
`PYTHONHASHSEED=3145`; five selected owner mutants killed; mypy passed
118 sources, Ruff lint/format and `git diff --check` passed. These are local
SQLite tests, not live HA evidence.
