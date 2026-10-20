# A2 charged marker in loss-free cycle owner — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at `969d4a3`, with
`L0-RETRY-QUEUE` dependencies. `LossFreeCycleOwner` now admits every
completed cycle marker to the shared queue, including a cycle with no facts.
It leases the exact original marker and fact prefix, rejects any intervening
loss, and acknowledges them only after the matched SQLite result. A marker
that cannot fit blocks this narrow loss-free path with its continuity
obligation pending; overflow settlement belongs to the broader owner.

Five-method evidence:

- **Decision table:** nonempty and empty cycles retain a marker; failed and
  uncertain writes retain it for retry; a matched commit removes it; an
  overflowed marker refuses loss-free success.
- **Boundary values:** zero through four facts in a completed cycle; capacity
  at the global reserve versus ample marker capacity; same-cycle marker at
  the post-fact queue position.
- **MC/DC:** lease membership checks exercise marker mismatch, fact mismatch
  and late stream/global loss through focused owner cases. Independent audit
  checks run at seal and dispatch.
- **Property-based:** Hypothesis varies 0–4 fact counts and mixed state/event
  sequences of length 1–5, checking durable order and one marker per cycle.
- **Mutation:** 11 selected loss-free owner mutants were killed, including
  acceptance of an overflowed marker and acknowledgement without the queue
  receipt.

Full V3: 2,851 passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80
source files; Ruff lint/format and diff check passed. No live HA or
process-kill test ran. The remaining multi-cycle in-flight owner still
creates its markers outside shared queue admission.
