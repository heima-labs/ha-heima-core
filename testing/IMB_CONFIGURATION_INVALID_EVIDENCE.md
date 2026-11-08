# IMb — derived `configuration_invalid`

Layer 0 §4.7, Layer 5 §4.2 and §5.2. A reviewed breaking impact persists
`layer5:<reaction_id>` in the composed manifest. The Layer-5 definition remains
archived. The same SQL commit appends the disabled authority transition; the
next cycle cancels that Reaction's future jobs and stages a predecessor-sourced
terminal `available=False` decision fact through the existing removal path.
The authority projection reports `configuration_invalid` and the HA automation
feed reports `invalid`. Invalid definitions do not evaluate or schedule work.

Behavioral cases: breaking Actuator removal, retained definition and disabled
authority; decision terminal and job cancellation at the composition boundary;
unrelated Room edit and restart retain invalidation; restored Actuator plus exact
Reaction replacement creates a valid successor; semantic-only Sensor edit keeps
the definition generation and authority. The property test checks all subsets
of two invalidated Reactions, including empty and full boundaries, against the
exact decision-claim set. Existing terminal admission tests cover the common
Layer-0 write path; this slice checks its new Reaction input at the boundary.

Decision conditions exercised: breaking versus semantic-only; newly invalidated
versus retained invalidation; direct replacement versus unrelated edit; active
preview versus stored restart. The composite invalidation predicates are tested
with each condition changing the outcome while the other inputs are fixed.
Typed staging-error rules are unchanged. C-08 selected only changed decision
lines in impact, preview, authority and decision-claim functions: 117 mutants,
115 killed, 2 message-only survivors (the `Commit manifest differs` text),
no other survivors. SQL and HA calls reuse established wiring.

Final gates: 5,376 passed; Ruff format/check, mypy (312 files), economy and
diff-check passed. CA4-180/S5 is informational; its proposal UI belongs to I9.
No live HA lab run for IMb. Planning HEAD `6186cf6b` adds only CA4-189 for I6f.
