# I1 isolated HA V3 acceptance — 2026-10-29

The V3 Compose lab on port 18823 used Home Assistant 2026.6.3 and its own
ignored config and SQLite database. The existing V2 instance was untouched.
The lab configuration supplied a real template motion binary sensor and light
backed by two input booleans. HA `check_config` passed.

Two dedicated HA users were used: `heima-lab-admin` (administrator) and
`heima-lab-user` (non-administrator). Their long-lived access tokens entered
`i1_websocket_acceptance.py` only as environment variables. Neither token nor
password appears in the repository, script output, evidence or commit message.

The `before_restart` phase passed from an empty V3 database. It checked both
authenticated sessions; non-admin rejection of `change_set/apply` and
`objects/list`; initial `objects/list|get` with a null generation; four
`validate_edit` calls; five-layer preview and four field diffs; wrong
fingerprint and stale-base rejection without mutation; first apply; exact
operation retry; rejection of the old null base after installation; and active
Room, motion Sensor and light Actuator queries.

After the HA container restarted, `after_restart` passed: `objects/get` returned
the same composed generation and all three object kinds. The `cleanup` phase
revoked both dedicated users' refresh tokens, verified that both access tokens
were rejected, and temporary credential files were removed from host and
container. The dedicated HA user records remain only in the ignored lab
`.storage/auth` directory.

The first dry run found that `objects/get` tried to serialize a staged Sensor
through the plain JSON codec, which rejects its prepared payload bytes. The
new active Sensor regression failed with that `ValueError` before the fix and
passed after the query reused the Layer-2 canonical definition projection.
The failed lab database was reset only within this isolated V3 instance before
the full passing sequence.

Verification: the full V3 suite passed, 4,491 tests with seed 3145; Ruff check
and format passed on changed Python files; mypy passed on 277 V3 source files.
Mutation testing is exempt under C-05 because the changed production path only
wires a query to an existing definition projection; it introduces no decision,
safety or authority logic. The test-only-reachable module count stayed
115 → 115 (`scripts/v3_code_economy.py`).
