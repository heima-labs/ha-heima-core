# HM-1 retention storage evidence

Classification: persistence integrity and temporal logic (P-14).

- Decision table: stable latest state is protected; superseded state and events are
  eligible; `ready` audit events become eligible after retirement; count work is
  scoped to over-ceiling types; watermark work starts only with positive bytes.
- Boundaries: 0/positive record bytes, 50,000/50,001 records, oldest `when` at
  and before a cutoff, exact footprint limit, and deadlines on/off the microsecond
  grid. A measured ratio survives a negative retained-byte delta.
- MC/DC: state/event and latest/superseded, ready/retired, count due/protected,
  measurement absent/present and bytes zero/positive each change a step decision
  in focused SQLite tests. No invalid unbound stream is admitted by the fixture.
- Property: 20 generated event counts and ceilings compare durable count/bytes
  after a step with an independent SQL recount. Hypothesis shrinks failures.
- C-08: final focused mutmut selection (indexed selector, earliest/due,
  one-stream steps and changed batch counter path): 570 killed, 94 survived,
  225 not checked (unchanged batch lines outside this slice). Triage found 78
  message-only survivors. One behavior survivor (`WatermarkRetentionStep` result
  `limit_exceeded=None`) was killed by a new assertion and a direct mutant test.
- Other non-message survivors: three `<`→`<=` stream-order comparisons cannot
  change a result because chronology includes the unique fact primary key;
  three initial `latest` values are overwritten by the guaranteed first delete;
  the measured-byte nullity pair is enforced together by the table CHECK;
  retained canonical fact bytes cannot total exactly one byte; event candidates
  enter the batch in nondecreasing time, making redundant minimum assignments
  equivalent. Three survivors are on unchanged append-once batch lines, outside
  C-08. No behavioral survivor remains unexplained.

HM-1 intentionally leaves the storage step and due-read modules without a live
production importer; HM-2 is their named consumer. Removing the old maintenance
composer also leaves three metadata operations for HM-3. The economy baseline
for no-production-importer modules moves from 24 to 28 for that planned gap.
