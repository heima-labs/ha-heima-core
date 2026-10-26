# Layer-3 household-context learning classification

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 3
§4.2 CA4-123 defines behavior learning when any feature, outcome or
learner-specific episode member reads a person-related fact. The pure
classifier implements the exact core-owned fact-type list and prefixes.
A fact used only as an anchor or cohort boundary is excluded from the
classification. No household-context censoring or live abstention occurs
in this slice.

| Test technique | Evidence |
|---|---|
| Decision table | Every listed exact type/prefix classifies behavior; physical inputs and empty inputs classify physical; outcome and episode member slots count while anchor-only slots do not. |
| Boundary values | Empty, one and multiple slots; prefix stem alone versus one suffix segment; person-related anchor with physical feature. |
| MC/DC | Feature, outcome and episode-member presence independently cause behavior; anchor presence independently leaves physical unchanged; invalid tuple/member type rejects. |
| Property based | Thirty seeded lists drawn from physical fact types stay physical. |
| Mutation | Isolated copy runner killed omitted household prefix, omitted exact presence type and incorrectly included anchor; no selected survivors. |

The new test first failed at collection because the module did not exist.
Twenty focused tests passed at Hypothesis seed 3145. Full-suite and static
results are recorded in WORKING_CONTEXT. No live HA test, planning edit,
push or merge.
