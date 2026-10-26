# C1 Layer-3 causal sequence feature staging

Owner: planning Layer 3 §4.2, §9 at `b74eb49` (CA4-159 exact event inventory).
Scope: declaration staging only. A staged sequence records the source owner and
validated finite `window`/`max_items`; historical reconstruction, equal-time
canonical sorting, observation/retention coverage, family value shape and complete
`SampleBinding` admission are later work. The spec has no global numeric sequence
ceiling, so the caller supplies a positive `max_sequence_items` resource budget.

## Decision table

| Source and declaration | Expected staging result | Test |
| --- | --- | --- |
| Exact state claim; valid feature and count within budget | Admit state owner | `test_state_and_event_sequences_stage_exact_claims_and_bounded_limit` |
| Exact event declaration; valid feature and count within budget | Admit event owner | same |
| Event type claim without exact declaration; wrong location | Reject | `test_event_type_claim_without_exact_declaration_rejected`, parametrized invalid source |
| Missing type claim, wrong state location | Reject | parametrized invalid source |
| Empty/duplicate name or invalid requiredness/representation | Reject | metadata and duplicate tests |
| Nonpositive/window with invalid forged value, nonpositive/overbudget count | Reject | forged window, count boundaries |
| Empty feature tuple | Admit empty tuple | collection boundaries |

## Boundary value analysis

- `max_items` 0, 1, cap and cap + 1; budget -1, 0, positive, and boolean
  (bool is not an integer budget). Both sides of the positive and upper bound
  transitions are exercised.
- Empty tuple and a duplicate name; present and absent exact event declaration.
- A forged zero-second `Window` is revalidated so bypassing its constructor
  cannot admit a nonpositive window.

## MC/DC

- For `1 <= max_items <= budget`, 0 versus 1 isolates positivity with the
  upper bound true; cap versus cap + 1 isolates the upper bound with positivity
  true.
- In event source selection, matching event type versus matching state type
  isolates emission kind; matching event versus unknown type isolates pattern
  match. Exact event declaration presence is independently toggled while the
  type claim remains present.
- Required with representation versus without, and optional with registered
  representation versus missing/unregistered, exercise each shared metadata
  condition used by this stager.

## Property-based testing

Hypothesis uses `max_examples=30, derandomize=True`. For every generated
positive count 1–100, `max_items == budget` is admitted and `budget + 1`
is rejected. This checks the relation across many budget values without
reimplementing the validator.

## Regression and mutation

- Before implementation, the focused test failed during collection with
  `ModuleNotFoundError: learning_causal_sequence_feature_staging`.
- Focused command: `.venv-v3/bin/python -m pytest -q -c pytest-v3.ini
  tests/v3/runtime/test_learning_causal_sequence_feature_staging.py`:
  23 passed.
- Three temporary source mutants, each restored in `finally`, were killed by
  the focused test file: remove upper budget check; route event sources to the
  state resolver; disable duplicate-name rejection. No survivors.
- Ruff check passed; mypy passed for the new source file. The parent integration
  checkpoint owns the full V3 suite and cross-module gates.
