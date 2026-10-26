# C1 Layer-0 frozen history buffer capture

Planning authority: read-only `b74eb49b`, Layer 0 §4.1 and §4.4. This
adapter copies exactly staged state/event stream slices from the two
short-term buffers at one `CycleInputBarrier`, then builds consumer-scoped
`FrozenHistoryView` readers. It uses explicit `HistoryWindowEvidence` per
requirement; the observation/retention owner must supply trustworthy
verdicts. It neither infers continuity from record absence nor reads disk.

## Decision table

| Stream/evidence | Captured result |
| --- | --- |
| State with at-or-before-start record and complete evidence | Latest predecessor plus changes through barrier |
| State without start seed | `None` |
| Event with complete evidence and no occurrences | `()` |
| Event at open left boundary | Excluded |
| Retention truncated or observation incomplete | `None` |
| Record after barrier instant/ordinal or missing evidence | Reject capture |

## Five techniques

- **Decision tables:** rows above, with both state and event streams.
- **Boundary value analysis:** state at the closed start and just before;
  event at the open start, just after and at the barrier; ordinal at/beyond
  the barrier; missing evidence key.
- **MC/DC:** complete versus incomplete observation with retention fixed;
  complete versus truncated retention with observation fixed; start seed
  present versus absent with the other evidence fixed.
- **Property-based testing:** Hypothesis generates 20 earlier state records
  and verifies only the latest strict predecessor survives capture.
- **Mutation testing:** temporary edits admitting the event left boundary,
  dropping the state predecessor and ignoring observation status were killed
  (1, 3 and 1 focused failures) and restored.

Focused tests passed 6/6 with seed 3145. The primary checkpoint records full
V3 and static gates. The runtime coordinator still must call this at the
barrier with authoritative coverage and distribute the readers.
