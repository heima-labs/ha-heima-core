# C1 stable composed Opening collisions

CA4-163, Layer 2 §2.7 and §9: two unnamed Openings with the same type and orientation in the same owner Room have the same composed-name stable reference and staging rejects them. The key uses `room_id`, never the current HA area name. An explicit name on one Opening, a different orientation, or a different owner Room makes this specific key distinct. This is the locale-independent portion of the contract; explicit-vs-composed and cross-key translated collisions still need the shipped renderer/catalog recorded in `clarifications/CA4-163_TRANSLATION_SOURCE.md`.

## Five methods

- **Decision table:** same room/type/orientation unnamed rejects; one explicit name, different room, or different orientation stages. Test `test_same_composed_opening_ref_collides_independent_of_live_room_name`.
- **BVA:** one unnamed Opening stages; adding a second identical one rejects. Same name key in a second Room stages. Test above.
- **MC/DC:** the collision membership decision changes solely when the stable type/orientation/room tuple repeats; each component is varied independently in the test above, with the others fixed.
- **Property:** Hypothesis permutes the two stable Opening IDs and collision remains invariant (`test_composed_collision_is_independent_of_input_order`, seed 3145).
- **Mutation:** isolated `tests/v3/mutation_composed_opening_name.py` verifies baseline then kills skip-collision, ignore-orientation, and ignore-room mutants. No selected survivor.

## Verification

- Focused Topology and solar tests: 36 passed.
- Full V3 suite: 4,678 passed, seed 3145. The first run found 13 Actuator tests sharing one invalid fixture with two unnamed east windows in one Room. Naming the second fixture window restored the suite; all 13 passed on rerun.
- Ruff lint/format: passed; mypy: passed on 259 V3 source files.
- `git diff --check`: passed. Live HA: not run.
