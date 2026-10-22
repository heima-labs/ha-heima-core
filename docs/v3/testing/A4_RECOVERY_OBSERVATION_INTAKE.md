# A4 recovery observation intake — 2026-10-22

Planning `718d16b`, Layer 0 §7.1/§13, Layer 2 §2.5 and CA4-151. One
process-start owner accepts fresh reads only for the pushed immutable set.
Before a member's first read it counts as unavailable; its first fresh read
reduces the unread count once. Later availability changes update the
unavailable count and last transition instant. Cycle input uses these stored
counts in O(1); membership admission is a frozen-set lookup. Layer 2's real
HA read producer and generation-cutover transfer are later integration work.

Decision table: first available read reduces both unread and unavailable;
first unavailable read reduces unread only; repeated same-state read changes
neither count nor transition time; true→false and false→true update both
availability and transition time; foreign member, nonboolean status and
backward time reject without mutation. Boundaries include zero/one/three
members and equal/later timestamps. Paired tests isolate first-read,
availability-change and membership conditions. Hypothesis generates repeated
boolean sequences and checks bounded counters and final availability.
Three selected mutations were killed: unread accounting, availability
changes and foreign membership.

The integrated test gives the O(1) availability classifier actual intake
counts. It does not compare checkpoint values or mint power episodes.
Full V3 suite: 3,156 passed with `PYTHONHASHSEED=3145`; mypy passed 116
sources, Ruff lint/format and `git diff --check` passed. These are local
tests, not live HA evidence.
