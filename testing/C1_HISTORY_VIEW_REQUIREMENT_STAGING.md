# Layer 0 §4.1 history requirement staging

Planning source: `b74eb49b`, Layer 0 §4.1 and §13. This block validates the declared union of current-cycle history requirements against exact composed state/event producers and a caller-supplied effective in-memory retention map. It returns each producer owner for later plan resolution. The map is the already composed per-stream effective horizon; Layer 0 §4.1 has a 15-minute default and deliberately no absolute maximum. No frozen view, coverage proof, writer, or runtime query is implemented here.

## Decision table

| Stream registered | Slice matches stream | Retained horizon | Unique id | Result |
|---|---|---|---|---|
| Yes | Yes | at least requested | Yes | Stage with exact owner |
| No | Yes | any | Yes | Reject unregistered stream |
| Yes | No | any | Yes | Reject slice mismatch |
| Yes | Yes | missing or shorter | Yes | Reject retention |
| Yes | Yes | sufficient | No | Reject duplicate id |

An empty active union is valid. A zero/negative/nonfinite `Window` cannot be constructed; an arbitrary number is not a `Window`. A lone-surrogate requirement id and direct construction of the staged result are rejected.

## Five techniques

- **Decision tables:** tests cover all rows above for both state and event streams, including a missing effective retention entry.
- **Boundary values:** `Window(899.999999)`, `Window(900)`, `Window(900.000001)` around the retained state horizon; event equality at `3600`; empty union; empty/non-string id; mismatched/unknown slice kind.
- **MC/DC:** in the per-stream decision, changing only slice kind flips acceptance for a registered state or event stream; changing only exact producer registration flips acceptance with kind and horizon fixed; changing only retention sufficiency flips acceptance with stream and kind fixed; changing only id uniqueness flips acceptance with two otherwise valid requests. In the closed-kind constructor check, a valid string, an unknown string, and a non-string each exercise one failing condition.
- **Property-based:** 80 deterministic Hypothesis examples assert retained horizon monotonicity: equal and longer horizons stage; a shorter positive horizon rejects.
- **Mutation:** `tests/v3/mutation_history_view_requirement_staging.py` ran an isolated-copy baseline and killed six selected semantic mutants: state/event kind checks, duplicate id, retention limit, state registration, event registration. This is selected mutation evidence, not exhaustive mutation coverage.

Regression-first: the focused test file first failed collection because the new module did not exist. One fixture correction added the explicit `presence.room` type claim; this was a test setup defect, not an implementation defect.

Focused verification: `pytest -q -c pytest-v3.ini tests/v3/runtime/test_history_view_requirement_staging.py` — 17 passed after integration checks. Selected mutations — 6 killed again. The parent integrator runs full V3 and static gates after merging concurrent slices.
