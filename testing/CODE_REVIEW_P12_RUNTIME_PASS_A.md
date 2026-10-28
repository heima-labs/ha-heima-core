# P-12 runtime pass A classification

Pass A covered simple `if type(subject) is not C: raise TypeError` blocks
where a parameter or `self` field had annotation `C` or a generic with origin
`C`. No mypy narrowing was required for these candidates.

| Classification | Guards | Reason |
|---|---:|---|
| Removed | 276 | Internal collaborator/value types already fixed by annotations |
| Kept | 1 | `GuestStayValue.active`: Layer-2 structured fact value contract (CA4-155) |
| Kept | 1 | `Room.floor`: Layer-1/2 spatial numeric/cardinality value contract |
| Moved | 1 of removed | `FactRef.previous_cycle` archive flag is now validated in `storage/decode_layer2_fusion.py` at the decode boundary |
| Deferred to D for mypy narrowing | 0 | Mypy remained green after removal |

64 test cases that only required the removed type rejection were deleted;
private-constructor and frozen-mapping tests remain. The archived malformed
`previous_cycle` regression failed without a decoder check and passes after it.
Full V3: 4,728 passed (seed 3145). Ruff lint and format: passed; mypy:
268 sources passed. No live HA test or mutmut run (misuse-only refactor).
Baseline: 2,229 → 1,677 guard findings; no-production-importer count 41.
