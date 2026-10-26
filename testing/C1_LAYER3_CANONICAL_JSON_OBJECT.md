# Layer-3 canonical JSON object prerequisite

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 3 §4.2
defines the shared bounded `CanonicalJsonObject` for typed transform and
semantic parameters. This slice implements the pure validator; callers and
JSON text decoding remain separate integration work.

The validator accepts an object root, copies nested maps to read-only maps and
arrays to tuples, preserves declared array order and Unicode text, and checks
RFC-8785 encoding at a 16 KiB limit. It rejects unsupported Python values,
cycles, depth above eight, invalid Unicode, nonfinite floats, negative zero and
integers outside the exact safe range. Duplicate JSON object names must be
rejected by a text decoder before constructing a Python map; this function
cannot recover names already overwritten by parsing.

## Test design and evidence

| Technique | Evidence |
|---|---|
| Decision table | Valid object and immutable nested copies; non-object root; unsupported object/byte/callable; invalid numeric and Unicode values; cycle rejection while shared acyclic children remain valid. |
| Boundary values | Eight nested containers accepted and nine rejected; exact 16 KiB accepted and larger rejected; `2**53` and its negative rejected. |
| MC/DC | Object-root and member-type guards are exercised independently; float rejection has separate nonfinite and negative-zero cases; depth and size conditions have both sides covered. |
| Property based | Thirty-five seeded safe-integer arrays retain their exact input order after freezing. |
| Mutation | Isolated copy runner killed negative-zero, size and depth mutations; no selected survivors. |

The new tests first failed at collection because the module did not exist.
Focused tests: 21 passed at Hypothesis seed 3145. The full V3 suite and static
checks are recorded in the associated WORKING_CONTEXT checkpoint. No live HA
test, planning edit, push or merge.
