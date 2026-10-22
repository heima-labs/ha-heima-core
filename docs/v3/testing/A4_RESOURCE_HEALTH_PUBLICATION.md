# A4 resource health publication — 2026-10-22

Contract: planning `0ca57a3`, Layer 0 §§4.6/9 and Layer 8 §10.3. The slow-path publisher takes one immutable health snapshot, recomputes the retry-queue capacity from its measured enforceable memory limit or the approved floor, then hands that exact snapshot to a Layer-8 projection port. A stale probe retains its prior measured limit; an unavailable limit falls to the floor. Capacity changes do not retroactively erase queued/reserved bytes. The projection port remains a callback until Layer 8 is implemented.

Five-method evidence:

- **Decision table:** known limit above the floor threshold selects the memory share; absent limit selects the floor; failed refresh projects stale status while retaining the prior limit; shrinking capacity preserves reserved metadata. Tests map one-to-one to these rows.
- **Boundary values:** no probe; known 2 GiB limit; absent limit; reserved bytes above the new floor; generated positive limits from 1 byte to 8 GiB.
- **MC/DC:** the publisher's `probe is not None` condition independently changes limit selection; the separate probe availability case changes limit selection while the probe remains present. Projection receives the exact returned snapshot in both cases.
- **Property based:** 25 Hypothesis generated positive memory limits assert the published capacity is never below 32 MiB and does not exceed the maximum of the floor or known limit, seed 3145.
- **Mutation testing:** isolated-copy `mutation_resource_health.py` killed the two publisher mutations (ignoring the limit and omitting projection), in addition to five measurement mutations; 7/7 selected killed.

Focused resource tests: 10 passed before property addition; full V3 suite after the addition: 3,265 passed with a session-local Hypothesis `deadline=None` profile because pre-existing SQLite property tests intermittently exceed the default 200 ms deadline. Ruff lint/format and mypy 132 source files passed; diff check passed. Active cycle timing, Layer-8 implementation and diagnostic-change forwarding still need composition.
