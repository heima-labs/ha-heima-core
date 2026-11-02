# V3 implementation working context

Current state only. Update this file before a long step or handoff; preserve accurate
verified gates. Planning is read only at `../ha-heima-component-v3-planning`,
`feat/v3-planning` HEAD `6726a51d`. Read the map, decisions and code/policy rules once
per phase or when changed; read `CA4_RECONCILIATION.md` only after planning HEAD changes.

## Verified state — 2026-11-01

- Branch `feat/v3-implementation`: I1–I3 accepted in the isolated HA V3 lab on
  port 18823. I4a–I4c accepted. I4r plan docs commit `3747ff27`; token-economy
  rules docs commit `9074c8ce`.
- I4a: CA4-168 light channel and lab observation path; duplicate casa composer
  removed (test-only modules 70 → 69).
- I4b: direct routine Reaction staging and core light translation; first-install
  preview/apply, query and restart lab passed. Presentation and descriptor-label
  modules are consumed by I4i automation-state names.
- I4c: Reaction authority, resident consent, Person binding and typed HA
  governance; full suite 4,574 passed, isolated lab accepted (69 → 69).
- Trusted HA manual-origin proof remains open for I5 at CA4-171. I4d uses
  unknown/none for every non-Heima change and emits no manual-control event.
  Two I2b manual-forwarding mutants stay deferred until manual ingress exists.
  `clarifications/I4D_TRUSTED_MANUAL_ORIGIN.md` is closed for I4.

## Current slice — I4i HA entities in progress

Spec digest (planning `6726a51d`):
- L0 §4.8: exact core-declared state subscriptions; redeclare at generation boundary; first delivery after first cycle; changed fingerprint including availability; asynchronous after cycle commit; coalesce latest; isolate subscriber failures.
- L8 §10.1–10.3: room and casa occupancy binary sensors, health sensor, Reaction automation-state sensors; fact-backed unavailable until committed available fact; projection-backed unavailable until rebuilt; entities created/removed with committed objects.
- L8 §10.3/L0 §10.1: health error for no active manifest or failing durable write, degraded for active degradation diagnostic, ok otherwise; projection rebuilt at start, no polling.
- L8 §10.3/§12: Reaction mode notification_only→trial, authorized_awaiting_household_consent→awaiting_consent, automatic→automatic, configuration_invalid→invalid; blocked awaits Layer-6 tracker and is not emitted in I4i.
- L2 §2.7/L8 §10.2/§12: unique IDs from stable Heima identities; effective names via translation keys, HA area rename preserves id; Reaction descriptor label plus subject name.

I4h accepted (`51c7482c`); lab closed with tokens invalid, temporary users/Person
removed, original config restored byte-for-byte, V3 restarted on port 18823,
and backup deleted. I4i plan: vertical slices (1) committed-state observers and
occupancy entities, (2) health projection, (3) automation-state entities and
Reaction names. Each slice one DCO commit after focused tests, full V3 once,
scoped mutmut only for changed decision/safety/authority/temporal functions,
Ruff, mypy, economy (baseline 684 guards/26 no-production-importer/69 test-only).
One isolated lab acceptance after all slices, then full credential/config
cleanup and stop for review. No credentials currently exist. New modules must
have production consumers in the same slice (P-13). Layer-6 `blocked` is a
known limitation; no simulated state. If spec behavior is missing, write a
clarification and stop that dependent work.

Occupancy slice committed `aee073dc`: full V3 4,675 passed, Ruff/mypy clean,
economy 684/26/69. Scoped observer mutmut: behavioral survivors killed;
eight equivalent error/log wording or cleared-field falsy types.

Health slice committed `80bd703c`: `HealthProjection` consumes `RuntimeHealthTracker`
and `PersistenceHealth`; writer publishes matched mutating outcomes after settle
with listener isolation. HA enum sensor has en/it translations; active owner
publishes process-interruption, queue-overflow, clock-gap and follow-up
durability diagnostics after its turn. Full V3 4,681 passed, Ruff/mypy clean,
economy 684/25/67. Scoped mutmut on health projection transitions,
`PersistenceHealth.install_kind`, `SQLiteWriterHost.settle`: behavioral
unsubscribe/retained survivors killed; remaining 17 are pre-rebuild field
initialization, type-only casts or error/log wording. No lab credentials were
created.

Automation-state slice ready to commit: `ReactionAutomationFeed` consumes the previously
test-only Reaction presentation and descriptor-label validators, with en/it
descriptor resources. HA diagnostic sensors are default-disabled; modes map
trial/awaiting_consent/automatic, invalidation wins, and no blocked state is
emitted without Layer 6. Catalog and authority callbacks rebuild without
polling. Full V3 4,688 passed, Ruff/mypy clean, economy 684/24/65. Scoped
mutmut on mode mapping, catalog activation and authority application:
behavioral survivors killed; four remaining change only a validation error
message. Automation slice committed `47af2723`. The combined lab has not
started; no credentials exist.

Lab prerequisite found: `change_set/preview` and `apply` plus
`decode_change_set`/`commit_first_start` currently reject every non-null base.
I4i's rename/remove-in-change-set criterion therefore needs a minimal
post-install composed edit path under L0 §4.7. Implement a successor path for
metadata-only Room replace and removal of an unreferenced occupancy Room with
its Sensor/Fusion, retaining the Layer-5 archive. Add focused tests, full V3,
scoped mutmut, one commit, then the combined lab. No credentials created.
Successor WIP now stages exact-base Room replace and unreferenced
Room/Sensor/Fusion removal, checks object fingerprints and validates the full
candidate, then commits durably under the writer lease. Focused tests pass.
First full suite found a first-start websocket test-double missing the new
replay method; replay is now called only for an active successor. Focused
regression passes. Final full V3: 4,701 passed. Ruff (ruff-v3.toml), mypy
(304 files), format check clean. Economy at WIP: 688 guards (four new
exact-base/edit checks), 24 no-production-importer, 65 test-only. Scoped
mutmut on `decode_successor_change_set`, `commit_successor`,
`stage_change_set_preview` completed after added decision-table, replay and
delta assertions: 994 scoped mutants checked, 66 survived (chiefly error
wording, type-only casts, old preview metadata, and cancellation branch not
exercised by this slice). Then commit and run one isolated combined lab. No
credentials exist; lab scripts are in `/private/tmp/heima_i4i_*.py`, not in git.
Successor committed `640a6913`. First I4i lab attempt rejected initial preview:
duplicate effective Room name in the temporary two-room fixture. Reproduced
as a failing focused test, then gave the auxiliary Room a distinct name;
focused test passes. The first attempt closed fully: both tokens invalid,
temporary users/Person removed, original config restored byte-for-byte,
V3 restarted on port 18823, backup deleted. Fixture-only full V3 suite:
4,702 passed; Ruff clean. Separate test-only commit, then fresh combined lab.

## Completed slices

- I4a–I4c: accepted; I4b presentation/descriptor-label modules are consumed by I4i.
- I4d–I4f: accepted, including writer contention fix `29b965f4`; HA manual origin remains unknown/none until CA4-171 before I5.
- I4r: writer lease, active-cycle and startup refactors accepted (`9c26301b`, `5a3c5f14`); economy did not rise.
- I4r2: named typed cycle phases, relocated decision/apply/hold tests; C-05 relocation exemption; accepted `3b00a0f6`.
- I4g: delayed vacancy off and lab acceptance; accepted `ba962102`.
- I4h: end-to-end two-Reaction HA lab accepted `51c7482c`.

## Open decisions and limitations

CA4-171 owns trusted HA manual origin before I5. Full CA4-161 Layer-4 scope/
slot acceptance, remaining Layer-3–7 consumers, calendar diagnostics and the
Layer-5 catalog beyond this routine remain later work. Source-age expiry has
no staged active consumer; mass eviction latency is accepted (decision S-04).
CT-4 remains a release gate for automatic comfort-trajectory action.
