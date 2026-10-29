# I2d3a — Fresh-intake global overflow closure

The active queue retains its full append/accounting snapshot. After a durable
global opening, a later fresh Sensor/Actuator intake with a retained cycle
marker and fully settled obligations cuts the queue prefix and writes an exact
`global_queue_loss_closures_v1` receipt. The SQLite compare-and-set closes only
the acknowledged epoch. A later overflow uses a distinct epoch. A discarded
cycle marker cannot close either the process interruption or global loss.

Focused active-cycle tests (14) and full V3 suite (4,515) passed with
`pytest -o asyncio_mode=auto`. Ruff check/format, mypy on 280 modules and
`git diff --check` passed. Test-only-reachable modules: 71 → 70.

Mutmut ran `OverflowCycleOwner.seal` (39 mutants): 26 killed, 13 surviving
private error/shape guards; the original full suite exercises normal closure.
Mutmut produced 51 mutants for `HAActiveCycle._try_global_close`, but its
call tracing selected no tests despite the direct active-cycle integration
test. This is an unresolved mutation-tool selection limit, not a passing
mutation score. Retry failure and cross-restart restoration remain in I2d3b;
this slice makes no claim of recovered per-key baselines or complete history.
