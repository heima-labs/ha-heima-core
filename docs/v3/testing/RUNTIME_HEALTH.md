# Runtime health CA4-109/110 — impact before code

Source parent 7c77c49, prior uncommitted CA4-109 review/handoff reconciled. Planning
907fdf2 clean and read-only; read L0 §10.1/§13, registry/workflow, CA4-110 review/
backlog and L6 §4.2/§14. Owning dependency L0-COMPOSED-GENERATION unchanged.
No existing global error owner/manifest activation. Queue loss and resource-health
telemetry remain independent; no naming fix needed. SQL writer reports individual
outcomes only and must remain independent of runtime notifications.

Implement contracts/runtime_health.py, runtime/runtime_health.py and
runtime/persistence_health.py. Reuse canonical RFC8785/hashlib and EvidenceInstant.
Explicit run_id (host must supply fresh), 1-based per-run sequence, immutable
canonical occurrence. Constructor rejects noncanonical causes; builder normalizes
a validated tuple to distinct ASCII order. Repeated cause input emits None; retry
uses the identical prior occurrence object, held by its consumer (tracker retains
only its latest occurrence, not a journal). No Layer6/8 invocation or DAG input.

Persistence owner receives only actual mutating-write outcomes (including necessary
setup failure) or None for no outcome; no SQL exception classifier/probe/timer is
invented. Finite explicit kind inventory allows the current durable paths without
inventing a normative closed list. Failure/uncertainty updates one retained-failed
kind flag and the uncommitted-latest-failure flag. A committed write removes its
kind and clears the latter; owner release removes only retained-work state.
The error predicate is retained-failed-kind exists OR no commit since last failure.
Successful commits may still have backlog. Future host must preserve outcome order
and call tracker after outcome/release changes, supplying explicit manifest state.

Tests: full cause before/after decision table, canonical/hash/numeric/time boundaries,
six-step write scenario + nonretained generation/checkpoint + closed refusals;
MC/DC for the two-term persistence predicate and overall either-cause condition;
seeded sequence/idempotence/uniqueness and write-state properties; scoped mutmut
all three modules plus decorator/identity semantic supplements. Expected configs,
README/handoff and resolved clarification. No dependency/schema/HA contract changes.
## Results and reproduction

- Focused: **74 passed**; full V3 **2062 passed**, Hypothesis seed 3145.
- Ruff lint and format: pass (116 files); mypy pass (44 source files).
- Fresh scoped mutmut: 244 completed, 150 killed, 94 reviewed equivalents
  (92 exception-prose, two local-control/dataflow); zero errors/timeouts/skips/
  untested/interrupted. See RUNTIME_HEALTH_MUTANTS.md. Semantic seeds 10/10 killed.
- No production bug fix or normative choice required after CA4-110. The previous
  identity collision is superseded by [run_id, transition_sequence] and its new test.

Decision table: all 16 before/after cause-set pairs, including no initial error,
repeated identical causes, both causes at once and partial recovery. Boundary tests
cover empty/unknown/duplicate/unsorted causes; SHA digest length 63/64/65 and invalid
uppercase characters; primitive bool/int and safe-integer sequence limits 0/1/
2**53-1/2**53; canonical time; unknown write kinds and invalid outcome inputs.
The spec six-step scenario preserves failed facts across unrelated metadata success,
restores after fact retry even with backlog, and opens again on a new failure.
Nonretained generation failure restores on checkpoint commit; repeated None inputs
explicitly model read/setup/no-op/closed-refusal non-outcomes. Actual classification
is a future host responsibility, not inferred from a return from SQLite.run.

MC/DC: PersistenceHealth.write_failing is A OR B: A = retained failed kind exists,
B = no commit since latest failure. Table FF -> false, TF/FT/TT -> true. FF/TF and
FF/FT independently change A/B. All four states are built via actual interface
outcomes. Overall error's two cause inputs have the corresponding FF/TF/FT/TT
functional independence table; tracker implements it through a nonempty cause
collection, with no separate compound Boolean syntax. Remaining decisions are
single checks. Tests do not claim line/branch coverage is MC/DC.

Properties: generated cause histories preserve opened...restored episodes, contiguous
transition sequence, stable original occurrences and unique IDs within/across runs.
Generated write/release/non-outcome histories compare the incremental owner against
an independent retrospective oracle (latest observed failure/commit, latest attempt
and release per kind). No payload journal or queue/disk state is used as health proof.

```sh
.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3/runtime/test_runtime_health.py --hypothesis-seed=3145 -q
.venv-v3/bin/python -m pytest -p no:cacheprovider -c pytest-v3.ini tests/v3 --hypothesis-seed=3145 -q
.venv-v3/bin/ruff check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/ruff format --check --no-cache --config ruff-v3.toml custom_components/heima/v3 tests/v3
.venv-v3/bin/python -m mypy --config-file mypy-v3.ini custom_components/heima/v3
.venv-v3/bin/python tests/v3/mutation_runtime_health.py
```

No SQL host, actual activation, Layer6/8 delivery, HA live test or hardware benchmark.
The SQL writer/queue modules and their contracts remain unchanged.
