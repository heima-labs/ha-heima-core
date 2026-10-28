# V3 behavioral tests

Run the full suite with
`.venv-v3/bin/python -m pytest -c pytest-v3.ini tests/v3 --hypothesis-seed=3145`.
Install the hash-pinned runtime and development locks first, as described in
[TEST_ENVIRONMENT.md](../../docs/v3/TEST_ENVIRONMENT.md).

Mutation testing uses `mutmut` only. The configured source is the V3 package;
select a changed function or module at run time by mutant-name pattern, for example
`.venv-v3/bin/mutmut run "custom_components.heima.v3.contracts.timing*"`.
Record the generated, killed, message-only and other survivors in the commit
message, following [DEVELOPMENT_POLICY.md](../../docs/v3/DEVELOPMENT_POLICY.md).

Historical slice evidence remains in `docs/v3/testing/` and `testing/`.
