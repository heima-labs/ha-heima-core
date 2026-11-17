# I7 panel/backend payload contract evidence (2026-11-17)

- Trigger: during the I7 home configuration the panel produced payloads the backend rejected.
  Root cause: after CA4-193 (AD-r1/AD-r2) no test fed panel-built payloads to the backend;
  Node tests checked the forms alone and Python/lab tests used hand-written JSON.
- Fixes on `feat/v3-implementation`: field labels (`96b5bd65`), lux starter without evidence
  policy (`d3bb80c3`), evidence-policy error field and debug reason log (`17172525`), Stability
  delays as typed Windows and union select state (`7952674d`), and this block.
- This block: Layer-5 editable definitions now carry the complete `Location` field object
  `{scope, room_id, zone_id, room_ids}` for `subject`, `trigger.where` and
  `canonical_binding.where`, as L8 §6.2 CA4-193 requires ("configuration dataclass, field for
  field"). `layer5_definition_json.py` converts to and from the unchanged archive form;
  `room_ids` is `unsupported` (one place), a mixed room/zone Location is `invalid_value` at its
  field. Panel guard bindings start with the full Location. Fixtures and the AD, I4i and I4b
  lab scripts were migrated (lab scripts not rerun live).
- Contract test: `tests/v3/adapters/ha/test_panel_payload_contract.py` runs
  `tests/v3/support/panel_change_set.mjs` (panel `forms.js` starters plus `setPayloadField`) and
  stages the kitchen change set through decode, staging, preview and first-start commit, for a
  casa motion Sensor and for core person evidence. It fails on the previous codec (verified).
- Economy: guard ratchet 704 → 705 for the admin-payload trigger shape check in
  `decode_layer5_definition` (trust boundary, as D-AD-2).
- Gates: 5,624 V3 tests, Node 37, Ruff, mypy, economy, diff. C-08 mutmut not run on the codec;
  each new branch has a dedicated accept/reject test in `test_layer5_definition_location.py`.
