# A2 exact-prefix settlement after an uncertain receipt — 2026-10-20

Owning contract: planning Layer 0 §§4.2, 4.4 and 4.6 at clean `4b70938`, through `L0-RETRY-QUEUE` and its state-history/observation-coverage dependencies. The planning changes since the previous block affect audit records only.

When an uncertain follow-up is proven exactly durable and a later completed cycle is waiting, the in-flight owner now settles and acknowledges the proved prefix first. It keeps only the later cohort pending, then dispatches that cohort as a separate ordinary batch. The old `committed_prior` extension in this owner was removed. A prefix acknowledgement leaves all pending loss metadata queued: later overflow must still receive its own durable declaration. The original attempted forgotten-accounting boundary is frozen at dispatch, so a later discarded fact cannot be marked resolved during prefix settlement.

Five-method evidence:

- **Decision table:** an absent probe replays the original batch; an exact probe with no later cycle uses the exact accounting receipt; an exact probe with a later cycle settles only the proved prefix; a changed or partial SQL result fails closed. Existing absent/exact/partial SQLite tests cover the other rows.
- **Boundary values:** one late cycle, repeated five-cycle exact-prefix settlement, a seed on each side of the boundary, and a new global loss opening during an in-flight exact batch are covered on real SQLite files.
- **MC/DC:** the exact/absent and later-cycle branches are exercised independently by the existing receipt matrix. The prefix lease checks both exact membership and subset membership after late eviction; marker and fact mismatch remain rejected.
- **Property-based:** the existing generated multi-cycle append-length tests and queue overflow properties continue to pass. The new five-cycle case checks that each proved prefix is released before the next write, so the owner does not retain a growing predecessor chain.
- **Mutation:** the owner runner kills 33/33 selected mutants, including skipping the prefix settlement and acknowledging a late loss before its SQL write.

Verification: 2,854 full V3 tests passed at seed 3145 with `pytest-v3.ini`; mypy passed on 80 source files; Ruff lint and format, and `git diff --check` passed. No live HA or process-kill test ran. The compositor's direct `committed_prior` API remains available for callers that explicitly construct it; the in-flight owner no longer builds such chains.

Next: audit all A2 owners and SQL/queue paths against Layer 0 acceptance, then close A2 only if no required gap remains.
