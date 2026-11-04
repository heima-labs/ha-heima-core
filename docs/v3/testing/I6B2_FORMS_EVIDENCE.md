# I6b-2 forms evidence — 2026-11-04

- Scope: admin object lists for the seven D-I6-4 lab kinds; first-start add forms in
  the Lit inspector; `reactions/descriptors` supplies Reaction metadata; each draft
  calls `change_set/validate_edit` with the session change set. RFC 6901 errors are
  placed at the exact field path or at the form top.
- The browser keeps validated additions in memory and canonical edit order. I6c
  owns preview/apply and exit warning. S1/S2 own successor additions/replacements;
  current `objects/get` Layer-2 definitions are audit projections, so this slice
  shows their identity and does not present them as editable payloads.
- Node `npm test`: 12 passed. `npm run build`: passed; bundle committed.
- Python full V3: 5,187 passed. Ruff format/check: passed. Mypy: 309 files,
  passed. Code economy `--check` and `git diff --check`: passed.
- Isolated HA lab: I6a panel acceptance passed (admin and public panel visible,
  bundle HTTP 200, first-start roles and null generation). The lab check verifies
  serving and websocket registration, not interactive form rendering.
- C-05: frontend form mapping and websocket wiring are plumbing; mutmut not
  applicable. Typed staging validation remains backend-owned under C-08.
