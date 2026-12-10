# Panel end-to-end tests (Playwright)

**Status:** approved (2026-12-10, developer: Q1 both gates, Q2 fake notify, Q3 from `3.0.0b2`).

## Why

On 2026-12-10 the clean-HA acceptance passed through the websocket API while the real panel failed
the same flow (`_chooseGoal` built a Location without `zone_id`/`room_ids`; staging rejected the
Sensor at `/where/room_ids`). Websocket and Node unit tests build payloads by hand, so they cannot see
what the panel sends. These tests drive the panel the way a tester does.

## What runs

- **Tool:** Playwright for Node (`@playwright/test`, dev dependency only), next to the existing
  `npm test` and esbuild toolchain. Chromium only. No runtime dependency is added to Heima.
- **Target:** one Home Assistant container per run, image pinned to the `homeassistant` version in
  `hacs.json`, with a fresh `/config` holding `custom_components/heima` from the working tree and
  `default_config` plus `demo`.
- **Fixture setup (HA side only, by API):** onboarding, admin user, adding the Heima config entry,
  and HA registry facts that a real home already has (areas on the demo light and motion devices).
  Everything Heima does is done through the panel; no Heima websocket call in a scenario.
- **Login:** the HA login page, once per run; the session is reused by every scenario.
- **Selectors:** text and role selectors from the locale files (`en.json`), which pierce HA's shadow
  DOM. No CSS class selectors. A label change in the locale updates the tests by key.

## Scenarios

| ID | Flow | Pass condition |
|---|---|---|
| E1 | First start: accept the Room suggestion of the Kitchen area, answer enclosure, Preview, Apply | Preview has no errors; the Room is listed by its display name |
| E2 | Light goal: Automations → Kitchen → goal → accept the light and motion cards → Reaction form → Preview → Apply | One preview with no errors, one apply; Reaction shows Trial; To do shows its consent request |
| E3 | Recipient: Notifications → add recipient → pick the person and a `notify.*` service from the lists | The dropdowns have visible options; apply succeeds |
| E4 | Diagnostics: System → Download (24 h) | A JSON file downloads; no section reports `section_error` |
| E5 | Health: System → Health | Page renders the state; with a degradation code active, the banner names it and links here |
| E6 | Beta update (from `3.0.0b2` on) | Start on the previous release's fixture database; the panel lists the same configuration |

Every scenario also fails on: a browser console error, an HA log line at `ERROR` from
`custom_components.heima`, or a "This value is required"-style staging message on screen.

## How it is run

- `npm run e2e` starts the container, runs the scenarios, stops and removes the container.
  On failure it keeps a Playwright trace, a screenshot and the HA log under `test-results/`.
- Duration target: under 5 minutes for E1-E5.

## Where it is required (approved 2026-12-10)

1. **Release gate:** `docs/v3/RELEASE.md` step 4 (clean-HA acceptance) becomes `npm run e2e`, plus the
   manual checks that need a phone (notifications).
2. **Slice gate:** a slice that changes a panel flow covered by a scenario runs `npm run e2e` before
   its commit, like `v3-slice-gates`. Other slices do not.
3. **CI:** not in this step. GitHub Actions can run it later (Docker is available there).

## Decisions

- Q1: both gates above.
- Q2: the fixture adds a fake `notify` service (a test-only notify platform in the container
  `/config`), so E3 picks a real option from the list.
- Q3: E6 starts at `3.0.0b2`, when the first previous-release fixture exists.
