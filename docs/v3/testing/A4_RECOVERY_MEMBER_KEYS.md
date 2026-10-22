# A4 recovery member-key correction — 2026-10-22

Planning `718d16b`, Layer 0 §7.1 and Layer 2 §6. The prior member parser
required exactly one `/` in an actuator-channel key. Layer 2 declares the
key as `"<actuator_id>/<controlled_channel>"` but does not forbid `/` inside
either nonempty ID. A regression test first failed on `blind/group/front`.
The parser now requires the separator without imposing a single-separator
alphabet. Layer 2 remains responsible for constructing the key from its
staged IDs and rejecting actual member-key collisions in C1.

Decision table: empty member key rejects; actuator key without `/` rejects;
one or several separators accept; Sensor keys are unchanged. Boundary tests
cover empty/no separator/one/multiple separators. The kind and separator
conditions are independently exercised. Hypothesis generates nonempty
component strings including `/` and checks that concatenation remains
admissible. Two selected mutants were killed: restore exactly one slash and
omit the separator check.

Full V3 suite: 3,161 passed with `PYTHONHASHSEED=3145`; mypy passed 117
sources, Ruff lint/format and `git diff --check` passed. This is a parser
correction, not a decision about how Layer 2 serializes ambiguous component
pairs.
