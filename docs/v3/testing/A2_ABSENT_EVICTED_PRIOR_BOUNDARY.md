# A2 absent, evicted predecessor boundary — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `f4a5155`.
The latest planning change affected an audit README, not the normative
Layer 0 sections. A serialized follow-up batch may now prove a prior cycle
absent and omit that cycle's marker only when it carries the original
prepared boundary and a global loss declaration covering its cycle intake
through completion. It rejects an equal-copy marker and still checks every
omitted prior fact against durable loss coverage. This gives the in-flight
owner a safe SQL shape for exceptional boundary eviction.

Five-method evidence:

- **Decision table:** a retained prior marker must be in a cycle batch;
  an absent, evicted marker may be omitted with covered global loss; omission
  without the original boundary or with an equal copy rejects.
- **Boundary values:** one old accepted fact discarded as oversized, one
  old boundary later displaced by a new boundary, and a new marker-only
  cycle committed in the same SQLite transaction as global loss.
- **MC/DC:** the independent absent status, original-marker identity and
  global-loss coverage gates are exercised by the new and existing tests.
- **Property-based:** existing generated predecessor tests vary chain length
  and exact/absent durable states. The new loss case uses deterministic real
  SQLite to inspect which cycle marker actually became durable.
- **Mutation:** 21 selected compositor mutants were killed, including a
  mutant that accepts an absent prior without its lost boundary proof.

Full V3: 2,852 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint/format and diff check passed. No live HA or
process-kill test ran. The in-flight owner still needs to supply this proof
from its original queue marker and settle its continuity obligation.
