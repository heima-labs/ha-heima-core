# R1b staging error evidence

Scope: `actuator_staging.py` on `feat/v3-implementation`. Typed failures were
introduced by `312116a2`; this slice tests their public metadata and simplifies
canonical HA domain extraction from `split` to `partition`.

`test_r1b_error_contract.py` covers each produced Actuator/channel/core-binding
`code` and `field_path`, `params`, `/channels/0` and `/channels/1` paths,
`stage_actuators` binding to the offending Actuator, and decode-loop binding to
the edit. Behavioral cases cover weather exposure, distinct names, the stable
fingerprint and sorted recovery channels.

Mutation: removed `mutants/mutmut-stats.json` before the final run. Temporarily
restricted mutmut collection to `actuator_staging.py` and test selection to
`test_actuator_staging.py` plus `test_r1b_error_contract.py`, then restored
`pyproject.toml`. Name glob: `custom_components.heima.v3.runtime.actuator_staging.*`.
**667 generated, 558 killed, 109 equivalent, 0 other survivors, 0 no-tests.**
The 109 surviving diffs change only the log-only `StagingFailure` message or
labels used solely to form that message. Earlier non-message survivors for
weather exposure, name keys, fingerprints, recovery ordering and stored
inventory were killed by tests. The three `split` variants were equivalent for
a canonical entity ID with exactly one dot; `partition` removes that redundant
mutation surface while preserving behavior.

Validation: full V3 suite **4,931 passed**; Ruff format/check with
`ruff-v3.toml`, mypy on `custom_components/heima/v3`, code economy `--check`,
and Git diff checks passed.
