# I6e — Claude verification of the panel-built lab (2026-11-10)

Checklist: `testing/I6E_PANEL_CHECKLIST.md`. The developer configured steps 1–4 only through the
panel. Claude ran step 5 (composition comparison and behavior) and records the result here.

## Lab

- Separate isolated HA V3 instance on port 18824 (Compose project `heima-v3-i6e`), fresh Heima V3
  database, same pinned HA image and lab `configuration.yaml` as `tests/v3/live_ha`. The V3 code
  equals implementation HEAD `6d77c0ee`, which includes the I6e panel fixes `8480edb7`, `809d1983`,
  `30de2a9b`, `6d77c0ee`.
- Users: `stefanoadmin` (owner, administrator); `stefano` (non-administrator resident, HA Person
  `stefano`, user `99a801c0e662443fb690a56bbb822a7c`).
- Codex's lab on port 18823 was not used, because `lab_session` resets its database and config.

## Composition (step 5a)

Active generation 6, `composed-deed7c86e99bd…` (six panel applies). Each stored definition was
read from `layer_generations_v1` and compared field by field with the reference
`first_start_change_set` (`tests/v3/live_ha/i4i_acceptance.py`), excluding the S3-only `aux`
objects.

| Object | Result |
|---|---|
| Room `lab_room` | match |
| Sensors `lab_motion`, `lab_casa_motion` | match (entity, scope, fact type, mapping, default, admission, correlation group, recovery) |
| Actuator `lab_light` | match (hold 75 s, channel `on_off`) |
| Fusion `lab_room_physical` | match |
| Fusion `lab_casa_physical` | **differs:** `stability.to_false = null` (reference `1`). Origin unknown: the panel shows no saved fields, so it could not be checked (see I6g). No effect on the behavior run (casa stays present). |
| Person `stefano` | match |
| Guard profile `lab_occupancy` | match |
| Reaction `lab_entry_on` | configuration matches; display name `Lab Entry Lights` (developer typing; reference `Lab entry lights`) |
| Reaction `lab_vacancy_off` | match |

Authority: `stefanoadmin` staged `stefano` into consent authority and promoted both Reactions;
`stefano` granted both consents (`consent_granted_by` = resident user). Both modes `automatic`.

## Behavior (step 5b–c)

Probe: scratch script `i6e_behavior.py`, run inside the lab container over the HA websocket with
the two users' tokens (environment only). Governance ids were read from `overview` (CA4-184
resident revocation, CA4-190 administrator disablement). Two full runs plus one phase-3 run.

| Check | Result |
|---|---|
| Both Reactions `automatic` at start | PASS |
| Entry turns the light on | PASS, 0.22–0.24 s |
| Exit turns it off after Fusion dwell + 60 s | PASS, 61.1–61.2 s |
| Return before due cancels the off | PASS |
| External light change opens the channel hold; a new entry is not applied | PASS |
| After hold expiry the entry acts again | PASS, 0.22–0.24 s |
| Restart with a pending vacancy timer: the old timer does not resume | PASS (see note) |
| New vacancy after restart waits the full interval | PASS, 61.1 s |
| Resident revokes `lab_entry_on` consent; it stops | PASS (`authorized_awaiting_household_consent`) |
| `lab_vacancy_off` still acts | PASS, 61.1 s |
| Administrator disables `lab_vacancy_off`; it stops | PASS (`notification_only`) |

Note on the restart check (second run, reported as FAIL by the probe): the probe compared the light
state across the restart and saw the HA light entity pass `unknown` → `on` (11:43:33.7–11:43:34.6).
Heima facts show no action at the old due time (~11:43:55); the room became `absent` at
11:43:35.7, the first fresh `absent` after restart, and the light turned off 60 s later at
11:44:35.7. This matches Layer 5 §7.0.4 ("After restart the first fresh `absent` begins a full new
wait, with no historical edge or replay"). The FAIL is a probe artifact, not a Heima defect.

## Panel findings

- Fixed by Codex during I6e: versioned bundle URL, numeric hold duration after a form clear, Reaction
  name field in the add form, rename of a saved Reaction (`rename`, CA4-188).
- Not fixed, planned as I6g (`DEVELOPMENT_PLAN.md`): the inspector shows only the object id; saved
  definitions cannot be viewed, edited (`replace`) or removed from the panel.

## Verdict

I6e acceptance passes: the house built only from the panel reproduces the I4h composition (one
unexplained `to_false` value) and the I4h behavior. Tokens are to be revoked by the developer; the
18824 lab stays up for I6g and is then removed.

I6g closure: `lab_casa_physical.stability.to_false` was corrected from `null` to `1` through a
validated `replace` and apply in the same isolated lab. `objects/get` read back `1`; see
`testing/I6G_OBJECT_DETAIL_EVIDENCE.md`. The original I6e comparison above records the pre-edit state.
