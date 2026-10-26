# C1 Layer-3 SampleBinding structural assembly

Planning authority: read-only `b74eb49b`, Layer 3 §4.2 and §9. This block
assembles already staged declarations. It does not grant learner-family,
retention, current-buffer or runtime admission. `NoOutcome` remains subject
to the registered learning-family restriction.

## Decision table

| Anchor | Outcome | Result |
| --- | --- | --- |
| Interval | Point at anchor instant | Admit structure |
| Transition or event occurrence | Point at anchor instant | Reject |
| Transition or event occurrence | Point with positive horizon | Admit structure |
| Any staged anchor | Structural `NoOutcome` | Admit structure; family still decides |

The tests reject duplicate feature names across different feature kinds,
unstaged anchor/feature/outcome objects, invalid usage, empty id, nonpositive
or boolean version, and mutable feature sequences. Empty feature tuples are
structurally valid.

## Five techniques

- **Decision tables:** anchor/outcome matrix above.
- **Boundary value analysis:** version 0/1 and boolean, empty versus nonempty
  id and features, point horizon `None` versus `Window(1)`.
- **MC/DC:** the anchor-dependent point rule is exercised with each anchor
  kind while the outcome stays fixed, and with each point horizon while the
  transition/event anchor stays fixed. Duplicate names are varied while both
  features remain individually staged.
- **Property-based testing:** Hypothesis samples positive versions up to
  2^20 and checks that assembly preserves the value.
- **Mutation testing:** temporary disabling of cross-kind name uniqueness and
  point horizon rejection was detected by the focused suite (1 and 2 test
  failures); both edits were restored.

The focused regression failed at collection before this module existed.
Focused tests passed 15/15 with seed 3145. The primary checkpoint records
the full V3 suite and static gates.
