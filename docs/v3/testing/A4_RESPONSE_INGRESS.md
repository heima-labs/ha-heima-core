# A4 generic response ingress — 2026-10-22

Planning `0ca57a3`, Layer 0 §5.1.3/§7.4.1 and §13. A closed
`ResponseRequestDeclaration` registers only the three initial owner ids.
`ResponseIngress` calls its trusted HA authentication port to obtain both
`UserActor` axes, then checks current declaration, monotonic deadline, action,
actor category and duplicate delivery report. It mints independent ingress
and correlation ids only for accepted answers. Owner policy remains in the
recovery confirmation owner, which now receives the generic `VerifiedResponse`
with its exact owner id. The confirmation checkpoint coordinator declares
an open request or withdraws a terminal one only after its matched immediate
transaction succeeds; a failed checkpoint leaves ingress undeclared.

Decision table: unknown, unauthenticated, expired, unknown-action,
unauthorized and duplicate reports reach no owner; a resident or HA admin
passes the generic gate. Recovery's last-resort admin rule still runs in
its owner. Boundaries include `deadline-1`, exact deadline, unchanged
declaration and forbidden renewal/reopening. MC/DC varies resident role and
admin flag independently against a guest/no-admin reference, and varies
deadline presence/elapsed time. Hypothesis proves two distinct valid reports
mint distinct ids at all sampled instants before deadline. Three selected
mutations were killed: bypassed expiry, action vocabulary and duplicate
filter; together with prior recovery mutations the script kills nine.

Focused ingress/recovery/confirmation tests: 23 passed. Full V3: 3,246
passed with deterministic hash/Hypothesis seeds 3145. The authentication
callback is an explicit HA adapter port; its real user/Person lookup and
Layer-6 delivery connection remain for the active generation integration.
