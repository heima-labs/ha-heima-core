# HM-1-fix retention step mutation evidence

Classification: persistence integrity and temporal logic (P-14).

- Decision cases: count and watermark stop at a competing head, including a
  competitor seen earlier in binding order; time scans forward by stream ref.
- Boundaries: a record at the time cutoff remains, including when its stream
  precedes an expired stream. Regressions count head queries against bindings
  plus deleted rows. The pre-fix code failed four focused tests.
- MC/DC: tests vary the existence and age of a competing head, due count and
  watermark, and expired versus at-cutoff heads. Existing property tests compare
  counter and byte totals to an independent SQL recount.
- C-08 run on the changed selection and step functions: 405 killed, 75 survived.
  Triage: 60 message-only. Three behavioral survivors were killed by direct
  mutant tests after adding earlier-binding competitor and cutoff cases.
  One survivor belongs to unchanged `oldest_evictable` code. The remaining 11
  are equivalent: unique chronology makes `<`/`<=` and `>=`/`>` equal at these
  comparisons; initial `latest` is overwritten by the guaranteed first delete;
  `competing = ""` is overwritten before use; and the measured-byte/footprint
  nullity is coupled by the table constraint.
- After filtering the time binding query to requested types, a focused rerun
  of `_bindings` and `first_expired_stream` killed 52 mutants; 12 survived, all
  message-only. The first attempt at this rerun stopped during stat collection
  on an unrelated active-cycle retry test; the retry completed.
