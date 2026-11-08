# S2b-3 — Reaction removal

Layer 5 §4.2, §5.2 and Layer 8 §10.2 govern this slice. A successor remove
requires the current object fingerprint and a null payload. The Layer-5 catalog
omits the Reaction while the SQLite root, configuration generations and prior
transitions remain. The same composed commit appends a disabled authority head.
The composed preview carries replaced and removed Reaction IDs; staging,
governance and the active owner consume those sets without refiltering edits.

The active owner cancels the removed Reaction's delayed jobs, reconciles its
target anchors and holds under the absent authority mode (`authority_revoked`),
and queues the former decision claim as a terminal `available=False` fact in
the next cycle. The existing HA sensor catalog listener removes the entity
registry entry. The current V3 runtime declares advisory and consent-request
event types but has no producer or open-request owner, so no live instance can
remain open at this phase; `authorization_disabled` is the Layer-5 contract for
those owners when introduced.

Behavioral tests cover durable root and history retention, disabled authority,
catalog removal and restart, job cancellation, terminal decision scheduling,
untouched Reaction byte identity, stale/missing objects and non-null payloads.
The typed-error table asserts the full error tuple; a Hypothesis payload fuzz
guard checks the `/payload` pointer. Decision table: current/remove-null,
current/remove-non-null, stale, absent, and a second unaffected Reaction.
The removal boundary is the transition from one to zero catalog entries.
Two removals in one commit keep distinct authority transition IDs; that test
kills mutmut's constant-hash mutant 17 in a targeted check.
The changed compound edit selection is covered by remove and replace cases;
the typed staging checks use C-08's table/fuzz exception.

The completed C-08 selection generated 546 mutants in
`disable_removed_reactions` and `restage_routine_reactions`: 464 killed and 82
survived before triage. The triage filter identifies 56 message-only survivors.
The remaining staging survivors are pre-existing archive-validation branches,
typed-error checks excluded by C-08, runtime-no-op `cast` mutations, and opaque
generation-id presentation. The removal authority survivors change an opaque
transition-id prefix/tag or exercise a non-consent descriptor not installed in
this V3 phase. The constant-hash survivor is resolved by the two-removal test
and was killed by a targeted mutant run. The first mutmut invocation was
interrupted during its project-wide stats rebuild and left generated metadata
incomplete; the completed selection followed after repairing that metadata.

Final `bash scripts/v3_gates.sh CA4-180`: 5,337 tests passed; Ruff format/check,
mypy on 310 source files, economy and diff check passed. CA4-180/S5 is
informational and uncovered because proposal/adoption UI belongs to I9.
