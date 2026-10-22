# A4 clean-marker consumption — 2026-10-22

Planning `23d3e9d`, Layer 0 §4.1 and CA4-138. A clean-cycle marker can be
written only after a durable orderly observation stop and the latest durable
cycle marker for the same run. The marker stores the cycle and generation
identity needed for later `previous_cycle` pre-hydration. Startup consumes
it in the same SQLite transaction that opens the process interruption;
the separate orderly stop still decides the gap start. The token returned
to HA is a candidate and grants no value until the active generation and
declared keys are staged and checked.

Decision table: matching stop and last cycle → one marker; wrong run, stop
or cycle → reject; valid marker on startup → consume once; malformed or
mismatched stored marker → consume with no hydration token; opening rollback
→ marker remains for a later attempt. SQLite tests use a real file and an
HA startup. The latest-cycle property varies committed cycle count from
one to five. Four semantic mutants were killed: marker reuse, skipped stop
match, nonlatest cycle and mismatched-marker hydration.

Focused clean-marker and related startup/interruption tests: 60 passed.
Full V3 suite: 3,066 passed with `PYTHONHASHSEED=3145`. Mypy: 108 V3
source files. Ruff lint/format and `git diff --check` passed. Value
pre-hydration and the orderly-stop lifecycle remain separate A4 work.

Follow-up real-process test: a child process is killed with `SIGKILL` before
marker COMMIT, after marker COMMIT and after startup-opening COMMIT. SQLite
rolls back the first write; the second marker is consumed exactly once;
the third restart finds an open gap and no reusable marker. All three tests
passed. Full V3 suite after the follow-up: 3,069 passed; mypy 108 sources,
Ruff and diff checks passed. These are process-kill tests against SQLite on
disk, without live Home Assistant.
