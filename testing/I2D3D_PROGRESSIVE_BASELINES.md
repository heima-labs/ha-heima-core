# I2d3d — progressive baseline recovery

After a committed global queue invalidation, the active generation now reasserts
one unchanged Sensor, Actuator channel, or stable Fusion state per fresh complete
cycle. A changed state in the same cycle counts as its seed. The seed is attached
to the exact retained fact and written with the cycle batch; startup restores
committed seed identities from SQLite. A new global loss invalidates the prior
progress. A baseline assertion is admitted only when both its fact and the future
cycle marker fit without eviction. Deadline-only Fusion cycles do not consume a
baseline turn.

The first-start generation used by I1 and the isolated lab declares no
`max_source_age` gate. Source-age expiry has no active staged consumer in this
slice; no speculative scheduler was added.

Verification: focused HA active-cycle tests cover progressive Sensor, Actuator,
and Fusion recovery, restart seed restoration, and capacity refusal followed by
recovery. The exact-capacity boundary killed the surviving non-equivalent
`can_admit_baseline` mutmut mutant. Targeted mutmut runs covered 179 mutants in
state acceptance, active queue admission, and overflow seed handling; 131 were
killed and 48 survived. Most surviving changes alter exception text; older
overflow guard and discarded-append branches remain outside this slice's
behavioral coverage. Full V3 suite: 4,526 passed. Mypy: 280 source files clean.
Ruff on changed Python files and `git diff --check`: clean.

Test-only-reachable V3 modules: 70 before, 70 after.
