# A4 clean previous-cycle pre-hydration — 2026-10-22

Planning `23d3e9d`, Layer 0 §4.1, Layer 2 §5.8 and CA4-138. The clean
shutdown write now persists a bounded snapshot row for every declared
`previous_cycle` state key, including an explicit absent row. A present
value must match the latest committed durable state fact for that key at
the marked cycle. The snapshot and marker share one SQLite transaction.
Startup removes both in its durable interruption-opening transaction.

After a validated active generation is staged, the HA boundary compares
its ID and exact key declarations to the consumed marker, decodes the
stored fact bytes with the staged value decoder and installs the immutable
snapshot before the first DAG. A changed generation, omitted or unexpected
key, corrupt fact or absent marker yields no prior value. A second hydration
attempt is rejected. This adapter is a mechanism port: the future composed
generation owner must supply the validated active generation and decoder;
the current startup reader alone does not validate a generation.

Decision tests cover matching/mismatched generation, present/absent keys,
old durable state that must remain absent, stale snapshot value after a
later committed change, and single-use startup. SQLite uses real files;
Hypothesis varies latest-cycle count in the marker suite. Six semantic
clean-marker mutants were killed, including trust of stale state and loss
of an explicit absent key. Focused clean marker, previous-cycle and HA
startup: 50 passed. Full V3 suite: 3,073 passed with seed 3145; mypy 108
sources, Ruff lint/format and diff check passed. Live HA producer staging
and orderly-stop coordination still require their later owners.
