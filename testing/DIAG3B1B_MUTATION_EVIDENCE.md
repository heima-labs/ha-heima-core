# DIAG-3b1b mutation evidence

Mutmut was restricted to the 237 added or changed source lines in the eight
production files, using their Git diff line numbers as its covered-line map.
The final full pass generated 260 mutants: 245 killed, 15 survived. After
adding boundary, epoch, hold-reset, clock-init and diagnostics assertions,
the 15 survivors were run directly with `MUTANT_UNDER_TEST` against refreshed
focused tests: nine were killed and six remain equivalent under the runtime
contract.

- Two `cast(...)` mutations change only static annotations; `cast` has no
  runtime behavior.
- Two `ClockGapOwner.__init__` mutations change private initial `None` values
  to empty strings. `observe` overwrites both before the timing bridge calls
  `record_rearm`; even a direct pre-observe call returns without mutation.
- `ClockGapOwner.observe` changing `_last_gap_id = None` to `""` affects only a
  no-gap comparison. The timing bridge calls `record_rearm` only for a
  discontinuity, and every discontinuity opens a gap under Layer 0 §3.5.
- Weakening `assert size is not None and comparison.discontinuity is not None`
  has no effect for a valid comparison with a gap; the clock constructs both
  together. The assertion guards a violated internal invariant, not an input
  policy.

No mutant required a new product rule. The first full gate run had two
timing-sensitive active-cycle failures; each passed alone, and the next full
gate run passed. No CA4 scenario table applies to this slice.
