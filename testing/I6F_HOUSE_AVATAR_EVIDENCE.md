# I6f — house avatar (CA4-189) evidence

Second implementation of the I6f avatar part (plan item I6f (2)), after the 2026-11-13 review
rejected the first (reverted in `4874722b`): `overview` never received the avatar facts, and
viewers without a role got no avatar. Implemented by Claude while Codex is unavailable. Plan item
I6f (1), the graphics pass against the D-I6-5 mockup, is not part of this slice.

## Behavior

- `runtime/house_avatar.py` (pure): `select_avatar_state` applies the Layer 8 §5.5 precedence
  over casa facts; an absent or `available=False` fact passes to the next entry.
  `meteorological_season` maps the month and shifts by six months for negative latitude.
- `adapters/ha/house_avatar_feed.py`: `HouseAvatarFeed` declares committed-state subscriptions
  (Layer 0 observers, §10.3) for the six casa keys `household.planned_absence`, `presence`,
  `household.guest_stay`, `activity.sleeping|working|relax`, and stores the last committed fact.
  Nothing polls.
- `CommittedStateObservers.redeclare` replaces the whole subscription set, so the avatar keys
  are redeclared together with the occupancy keys at each generation boundary:
  `OccupancyEntityFeed.activate` takes the avatar declarations as `companions`. The shared
  `CommittedStateDeclaration` type alias moved to `committed_state_observers.py` (no behavior
  change).
- `heima/v3/overview` computes the avatar per request from the feed facts, the HA local date
  (`homeassistant.util.dt.now()`) and `hass.config.latitude`. `project_panel_governance` filters
  it by §4.1/§5.5: a resident (also a resident administrator) gets the selected state; a
  non-resident administrator, a guest and a user without a role get `home` with the season.
  Every `overview` result carries `avatar`, including the no-role and unconfigured cases.
- Panel: 28 WebP (256×256) and 7 state GIFs copied from the untracked kit into
  `custom_components/heima/frontend/avatar/` (no `*_away_alarm*`), served at
  `/heima_static/avatar`. The header shows `<picture>` beside the health chip; the GIF
  `<source>` has `media="(prefers-reduced-motion: no-preference)"`, so reduced motion gets the
  static WebP. Alt text `avatar_alt` = "Heima: {state} ({season})" with translated
  `avatar_state.*` / `avatar_season.*` keys (`en`, `it`).

## Scenario coverage (CA4-189)

| Scenario | Test |
|---|---|
| S1 | `test_house_avatar.py::test_planned_absence_takes_precedence_over_away`; feed test; projection resident test |
| S2 | `test_house_avatar.py::test_casa_activity_selects_after_absence_ends_and_residents_return` |
| S3 | `test_panel_governance_projection.py::test_only_a_resident_sees_the_selected_avatar_state`; websocket test |
| S4 | `test_house_avatar.py::test_no_fact_selects_home` |
| S5 | `test_house_avatar.py::test_unavailable_presence_passes_to_guest_stay` |
| S6 | `test_house_avatar.py::test_negative_latitude_in_july_selects_winter` |
| S7 | `test_panel.py::test_bundle_offers_the_avatar_animation_only_without_reduced_motion`; Node `avatar.test.js` |
| S8 | `test_house_avatar.py::test_armed_alarm_while_away_selects_away`; `test_panel.py::test_avatar_assets_are_28_stills_and_7_animations_without_away_alarm` |

## Spec observations (for planning, not blocking)

1. §5.5 entry 2 says casa `presence` "is `absent`", but the owning contract (Layer 4 §9.2) has the
   closed vocabulary `home | away`. The implementation selects `away` on `presence == "away"`.
2. §5.5 entry 4 reads casa-scoped `activity.sleeping|working|relax`, but the initial profiles are
   room-scoped only (Layer 4 §9.4/§9.5; the activity resolver rejects a non-room scope). No casa
   activity claim exists today, so `sleeping`, `working` and `relax` are never selected in
   practice; the implementation follows §5.5 as written (absent fact passes).
3. `household.planned_absence` / `household.guest_stay` are core-producer facts (Layer 2 §2.9),
   but their producers are not yet run in the cycle; until then they are absent and pass.
4. §5.5 "recomputed from committed state, never polled": the server side is observer-fed. The
   panel reads `overview` on load and navigation; live push to an open panel needs the §13
   `subscribe` command, which no slice implements yet.

## Gates and test design

- P-14 classification: avatar selection is decision and temporal logic and the resident filter
  guards resident data, so the five techniques apply; the feed, handler, static path and panel
  markup are wiring with focused tests.
- Decision table: one row per precedence pair and per entry alone (`test_house_avatar.py`).
  BVA: every season boundary month (2/3, 5/6, 8/9, 11/12) and latitude `0.0` versus `-0.5`.
  MC/DC: availability alone and `active` alone flip each entry while the value is held.
  Properties (Hypothesis, derandomized): a lower entry never displaces a higher selection; the
  south sees the north's season six months later.
- mutmut (`house_avatar.*` and `x_project_panel_governance*`, one run): house_avatar 50
  generated, 49 killed, 1 survivor equivalent (`(index - 2) % 4` equals `(index + 2) % 4`);
  projection 190, 185 killed, 5 survivors `cast(None, …)` on unchanged lines (runtime no-op);
  message-only 0. Every mutant on the avatar lines killed.
- Final gates and Node counts are in the commit message.

## Lab 18824

Component synced to the lab mount and container restarted. Heima V3 started with no Heima
error in the log. `/heima_static/avatar/autumn_away.webp` → 200 `image/webp`, `away.gif` → 200
`image/gif`, `autumn_away_alarm.webp` → 404. Bundle SHA-256 prefix `c8f06f75f86a817d`. The
`overview` read and the header rendering are not yet checked: the developer's visual check on
18824 is pending (resident, non-resident administrator, reduced motion).

Developer visual check (2026-11-14): the 48 px avatar was too small; enlarged to 96 px (72 px
under 600 px width), bundle SHA-256 prefix `fc2c39f7bebc5606`, accepted on 18824.
