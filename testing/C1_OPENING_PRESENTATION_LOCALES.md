# C1 Opening presentation locales

Layer 2 §2.7 and §9, CA4-163: one closed `en`/`it` catalog now provides Opening type/orientation labels to both the composer collision check and effective-name renderer. Composed collision keys use the translated prefix plus stable `room_id`. Rendering uses the Room `display_name` or the current HA area name supplied at render time; changing that live name changes only displayed text. Explicit Opening names are compared with composed text in every shipped locale when the Room has a stable explicit name. A live HA area name is excluded from this staging collision check by §2.7's live-name exception. Reaction catalog naming remains separate Layer-5 work.

## Five methods

- **Decision table:** unnamed same-prefix/same-Room Openings collide; different orientation or Room does not; an explicit name equal to a composed rendering in either locale collides when the Room name is explicit; an HA area rename changes rendering but not the collision decision. Tests in `test_opening_presentation.py` and `test_topology_staging.py`.
- **BVA:** one Opening stages; a second same-key Opening rejects; 64-character explicit-name limit remains owned/tested by `test_topology_staging.py`. Neither locale has an unhandled closed orientation.
- **MC/DC:** the composed collision key independently varies prefix and Room identity; explicit-vs-composed check varies stable explicit Room name, locale rendering, and explicit matching text with other conditions fixed. The existing same-reference and new locale cases cover those condition/outcome pairs.
- **Property:** Hypothesis samples every closed compass orientation and checks that both shipped locales resolve a nonempty prefix with the same stable Room reference, seed 3145.
- **Mutation:** updated isolated `tests/v3/mutation_composed_opening_name.py` verifies baseline and kills skipped collision, lost orientation, lost Room identity, omitted Italian collision and rendered Room ID. No selected survivor.

## Verification

- Focused Opening presentation/Topology: 29 passed.
- Full V3 suite: 4,712 passed, seed 3145.
- Ruff lint/format: passed (705 files); mypy: passed on 261 V3 sources; `git diff --check`: passed.
- Live HA: not run. Renderer receives live area names through an explicit port; no Layer-8 panel is wired yet.
