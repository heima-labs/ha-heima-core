# C1 clock-gap hot-history continuity bridge

## Contract and scope

Planning `b74eb49b`, Layer 0 §§3.5, 4.1 and 4.4. The existing
`ClockGapOwner` records independent clock corrections and issues opening and
closing receipts only after matched SQLite settlement. The new
`ClockGapContinuityBridge` projects those intents into `InProcessContinuity`
for a current-cycle frozen history read. A pending boundary must not become
complete observation. The coordinator must serialize `sync` with clock
observation, writer settlement and history freeze; the bridge neither drives
SQL nor proves fresh HA intake or process-interruption closure.

## Five-method evidence

| Decision-table row | Owner state | In-process result |
| --- | --- | --- |
| 1 | No correction | No new gap |
| 2 | Opening intent, no closing intent | Open process gap, untrusted metadata |
| 3 | Both intents, no receipts | Closed known extent, untrusted metadata |
| 4 | Opening receipt only | Closed known extent, untrusted metadata |
| 5 | Both matching receipts | Same gap, trustworthy metadata for later windows |
| 6 | Repeated sync | Same single report per correction ID |
| 7 | Independent corrections with equal bounds | Distinct gaps |

`test_pending_opening_and_closing_remain_untrusted_until_both_receipts` covers
rows 3–6 and verifies a later event window changes from incomplete to complete
only after the second receipt. `test_periodic_open_gap_closes_only_on_next_cycle_and_matched_sql`
covers rows 1–5 for a periodic detection. The generated independent-correction
test covers row 7. The owner’s existing tests cover failed SQL settlement.

Boundary values: zero corrections, one correction, repeated same correction,
and up to five independent same-boundary corrections; open versus just-closed
at the next cycle and an event window starting at the excluded closing
instant. The latter remains incomplete while closing metadata is pending and
becomes complete only after both receipts.

MC/DC: the acknowledgement gate has two sequential necessary conditions.
With no opening receipt it stays unacknowledged; with opening but no closing
receipt it stays unacknowledged; with both it acknowledges. The close gate
is exercised by an open periodic gap, its first closing intent and repeated
sync after close. Changing a previously recorded closing instant is excluded
by the immutable `ClockGapOwner` contract; it fails closed if encountered.

Property-based test: Hypothesis generated 1–5 independent corrections with
identical bounds; the projected multiplicity always equals the owner count
and pending receipts never mark process metadata trustworthy. Seed 3145.

Mutation test: `tests/v3/mutation_clock_gap_continuity.py` copied source and
tests into an isolated directory and killed all three selected mutants:
omit opening, omit closing, and acknowledge before closing receipt. No
survivors in this selected scope; this is not a global mutation score.

## Verification and limits

Before implementation, the new test module failed collection because the
bridge did not exist. Focused suite:
`.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
tests/v3/runtime/test_clock_gap_continuity.py
tests/v3/storage/test_clock_gap_owner.py
tests/v3/runtime/test_in_process_continuity.py --hypothesis-seed=3145`
passed 20 tests. Three selected mutants were killed. Ruff lint and changed-file
format passed; mypy passed 239 sources; `git diff --check` passed. The shared
full V3 suite passed 4,439 tests with seed 3145. No live HA test, planning
edit, push or merge.

The bridge is truthful only when the coordinator invokes `sync` before a
frozen-history read and the concrete `ClockGapOwner` contains every detected
correction. It does not report source-age, queue-overflow or process-startup
gaps, nor convert a runtime intent into durable history proof.
