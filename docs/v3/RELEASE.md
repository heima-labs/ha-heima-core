# V3 beta release procedure

Use this procedure for `3.0.0b<N>` beta builds. The release tag is
`v3.0.0b<N>`. Keep a beta's committed configuration compatible with the next
beta; see [CODE_RULES.md](CODE_RULES.md).

1. Set `custom_components/heima/manifest.json` to `3.0.0b<N>` and add the
   build's changes to `CHANGELOG.md`.
2. For `N > 1`, copy a checkpointed SQLite backup containing a committed
   configuration from the previous published build into
   `tests/fixtures/v3/released_builds/3.0.0b<N-1>/v3.sqlite3`. Capture it from
   the **released** build with SQLite's backup API or `VACUUM INTO`, after
   confirming the fixture has no personal data or secrets. Do not copy a live
   database without its WAL. Commit the fixture with the release preparation.
   For `3.0.0b1`, no previous release exists, so the test skips.
3. Run `bash scripts/v3_gates.sh`, `npm test` and `npm run build`. The
   previous-build test copies that fixture to a temporary path and starts the
   current build on it, asserting that the committed configuration loads.
   Resolve any compatibility failure before release.
4. Run `npm run e2e` (panel end-to-end scenarios E1-E5 on a clean Home Assistant
   container, `docs/v3/testing/PANEL_E2E.md`; E6 from `3.0.0b2`). Then do the manual checks that
   need a phone (health and consent notifications). Record the HA version used and set
   `homeassistant` in `hacs.json` to that exact version **before tagging**.
5. Deploy the verified build at home and check it before sending it to testers.
   Deployment requires separate authorization and a specified target.
6. With the developer's explicit release request, create tag `v3.0.0b<N>` and
   publish a GitHub **pre-release** from it in `heima-labs/ha-heima-core`.
   Pushing the tag and publishing the release each require the developer's
   explicit request; slice completion alone does not authorize either action.
