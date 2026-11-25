# D2 SUG-3 dismissal evidence

- Contract: L8 §6.5 “Dismissing”; CA4-197/S15 and CA4-211/S6.
- Added an installation-wide HA `Store` for dismissed `SuggestionKey`s, admin dismiss/restore
  commands, optional dismissed results, and pruning when list recomputation no longer yields a key.
- Focused tests: `tests/v3/adapters/ha/test_object_websocket.py` — 30 passed. Includes restart,
  shared admin view, restore, vanished source, sibling-to-catalog transition, malformed storage,
  and Hypothesis key-set round trips.
- Full gates in the workspace shell (Node 21.7.1): 5,880 passed, one opt-in skip; Ruff format/check,
  mypy (333 files), economy and diff check passed. An initial login-shell gate selected broken
  Node 20.5.0 linked to absent ICU 73; rerun in the workspace shell passed.
- Spec coverage: CA4-211 all six scenarios covered. CA4-197/S4 and S5 are out of D2; S14 is
  ordinary hold/divergence behavior outside this slice; S16 is panel behavior in SUG-4.
- C-08 targeted mutmut on `suggestion_dismissal_store`: 85 killed, 22 survived; 16 are message-only
  and six replace `cast` typing arguments, which are runtime no-ops.
- No spec question or implementation decision remains open. No deployment.
