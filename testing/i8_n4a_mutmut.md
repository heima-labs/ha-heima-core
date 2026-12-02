# I8 N4a mutation triage

Scope: changed decision paths in `NotificationDelivery._deliver_record`,
`_deliver_fact`, `HASystemHealthNotifications._deliver`, and
`render_system_health`. The full mutmut baseline hit an unrelated active-cycle
test; the scoped run selected the changed notification and setup tests.

Run: 238 mutants, 193 killed, 45 survived. Triage classified 21 as
message-only. Subsequent targeted tests killed the missing-locale default,
multiple-cause separator, and delivery-callback exception mutants. The
corrupt-audit test covers the previously absent read-exception branch; it was
not included in the scored run. No score is claimed for these later tests.
The audit-fact read and per-item tag/address functions had a separate scoped
run: 55 mutants, 34 killed, 21 survived. Sixteen changed only messages;
two changed unknown-kind exception text; three changed guards already implied
by the SQL filter and validated queued-fact decoder.

The remaining survivors affect diagnostic count arithmetic after a single
observed failure, log argument wording, the HA `language` attribute default
(which Home Assistant supplies), the guard against an unregistered fact type,
and the internal success label. Their mutations do not alter the specified
channel, ready/delivered transition, text, endpoint payload, or closed HA
event for the registered `system.health` delivery path. Exact diagnostic
counter totals and log wording are not specified by L6. The test suite checks
that each affected failure produces a diagnostic.

Decision cases: zero eligible administrators -> fallback; one or more eligible
administrators -> all endpoints; one accepted endpoint reaches its recipient;
any unreached recipient -> ready. Boundary
cases cover zero, one and two endpoints, missing and corrupt audit facts, and
one to three causes in both locales. Recipient order tests make each recipient
success condition independently affect the all-reached result. The item tag
and address are fixed for `system.health`; no generated input property adds a
new contract distinction in this slice.
