# A4 HA orderly-stop coordination — 2026-10-22

Planning `23d3e9d`, Layer 0 §§4.1/4.4 and A4 plan. `HAStartupRuntime`
now closes an interruption only from a complete intake barrier and keeps
the original evidence across failed SQL retries. Its shutdown owner first
quiesces intake, waits for the clock recurrence, freezes the accounting
barrier, drains accepted work, then writes an orderly observation stop.
Only after the stop's matched COMMIT may it write a clean-cycle marker.
The marker snapshots the exact prior-cycle values; an absent last clean
cycle produces no marker. Failed stop and marker writes retain the same
intent for explicit retry. A cancelled wait settles the exact worker
result before cancellation is reported.

Decision table: complete inventory and all written obligations → stop;
missing producer proof, blocked producer or pending audit → no stop;
failed stop → retry same barrier; failed marker → preserve durable stop and
retry marker; no last clean cycle → stop without hydration marker. Tests
cover callback order, cancellation, intake-closure retry, empty and busy
drain. The inventory-complete and producer-blocker predicates have their
reachable MC/DC combinations. Hypothesis varies zero through four audit
obligations and proves every one needs a matched receipt. Five semantic
mutants were killed, including skipped clock/drain and fabricated producer
completeness.

Focused orderly-stop tests: 9 passed. Full V3 suite: 3,082 passed with
`PYTHONHASHSEED=3145`; mypy 109 sources, Ruff lint/format and diff check
passed. The active producer coordinator must supply truthful intake,
inventory, last-batch and lifecycle ports in B1/C3/D1. The current
unavailable-producer port cannot record an orderly stop.
