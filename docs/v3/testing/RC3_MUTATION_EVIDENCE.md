# RC-3 mutation evidence

Base `63dd40eb`. Mutmut selected the changed authority and persistence logic with
the RC-3 focused tests; the ordinary full V3 suite ran separately. The temporary
focused test selection in `pyproject.toml` was restored before the commit.

- System reconciliation: 294 mutants, 272 killed. Eleven survivors are on
  unchanged lines. Of the eleven changed-line survivors, six alter the ignored
  `kind` argument of non-Sensor encoding, two alter runtime-no-op `cast` types,
  and one adds trials of unchanged Rooms without changing the result. Two change
  held-addition automatic-end paths that cannot be reached with Room-only
  `staging_error` holds; the specified `None` form remains for future derived
  kinds. Focused regressions killed attribution, recorded-answer and multi-round
  variants seen in the first run.
- Held Room emission: 84 mutants, 75 killed, nine runtime-no-op `cast` type
  survivors. The direct cases cover held addition, changed definition and a
  missing-area diagnostic.
- Hold remove: 82 mutants, 63 killed, 16 message-only survivors, three equivalent
  fingerprint-kind survivors (`ReconciliationHold` encodes identically through
  `asdict` and the generic dataclass encoder). Held Room conflict: 18 mutants,
  14 killed, four message-only survivors.
- Hold archive decode: 142 mutants, 98 killed, 43 message-only survivors and one
  runtime-no-op `cast` type survivor. Invalid-field rows cover each closed
  archive condition. Typed staging failures are exempt under C-08.
- C-09: no compound decision remains on a changed line. The first unbounded
  `stage_rooms` selection generated 334 mutants and was stopped at the C-08
  limit; the bounded held-emission helper above replaced that scope.
