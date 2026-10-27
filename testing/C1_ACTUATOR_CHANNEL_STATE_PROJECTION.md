# C1 Actuator channel-state value projection

Owner: planning `b74eb49b`, Layer 0 §3.5/§5.1.1.1, Layer 1 bounded value and Layer 2 staged channel contract. This is a pure candidate projector. It does not admit a fact, allocate an order or claim that an observation was authenticated by Home Assistant.

## Decision table

| Input | Result |
| --- | --- |
| First valid observation after startup, gap or durable-only re-seed | Exact channel claim, available bounded `ChannelStateValue`, empty changed facets, no edge id, `origin=initial`, supplied barrier instant |
| Verified physical edge | Same claim, exact changed facets and edge instant; manual origin joins its edge id |
| Verified Heima/external/unknown edge | Visible physical change, no manual join id |
| Availability loss | Same claim, no value, `available=False`, supplied instant |
| Unknown channel, malformed facet, invalid proof or edge id | Reject before any candidate exists |
| Oversize complete value | Layer 1 size error |

## Five methods

- **Decision table:** `test_initial_edge_and_unavailable_candidates_have_exact_contract_and_times`, four nonmanual-origin cases, invalid edge cases, and oversize case cover the rows.
- **Boundary value analysis:** Empty/nonempty changed facets, one/duplicate/unsorted facets, empty edge id, and a projected value over 8 KiB are exercised. The edge instant differs from the barrier instant, proving the two clocks are not conflated.
- **MC/DC:** The changed-edge validity condition independently rejects missing id, empty changed tuple, nonstring facet, and noncanonical ordering while the valid edge passes. Manual versus each nonmanual closed origin independently changes presence of the join id.
- **Property-based testing:** Twenty seeded Hypothesis examples check canonical value stability across repeated scalar facet values and preservation of the supplied barrier instant and exact claim identity.
- **Mutation testing:** `.venv-v3/bin/python tests/v3/mutation_actuator_channel_state_projection.py` in an isolated copied test tree; four selected mutants killed: external edge falsely keeps join id, changed facets dropped, changed-edge instant replaced by a valid but wrong instant, unavailable candidate marked available. No surviving selected mutant.

## Verification and integration prerequisite

- Regression first: test collection failed for the absent projection module. After implementation, 45 focused projection/claim/edge tests passed with `--hypothesis-seed=3145`.
- Ruff lint/format, mypy module and `git diff --check` passed on the changed files. The shared full V3 suite passed: 4,439 tests with `--hypothesis-seed=3145`.
- `StateAcceptanceCoordinator.accept` currently fixes `HouseFact.when` to `cycle.when`, and `StateTransitionBuffer` currently requires one instant per cycle. The approved §3.5 interval allows a physical edge instant earlier than the cycle barrier. A separate cross-module change must admit this candidate with its own instant, preserve order and history invariants, then pair the verified manual event in the same ordered durable batch. Until then this projector is not an active publisher.

No live HA test, planning edit, push or merge.
