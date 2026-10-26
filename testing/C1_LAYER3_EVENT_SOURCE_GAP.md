# C1 Layer-3 exact event source gap — 2026-10-25

> Resolved by planning CA4-159 at `b74eb49b` on 2026-10-26: Layer 0 owns
> `EventProducerDeclaration` and an exact event inventory. The initial
> composition, Actuator derivation and Layer-3 staging are recorded in the
> two `C1_CA4159_*` evidence files. The text below is historical research.

Research only; no runtime event-source acceptance was added. The authoritative planning worktree was clean at `aa8ed5ba`. The implementation worktree was at `2134681e` when this follow-up began.

Layer 3 §4.2 (`layer3_learning_spec.md`) defines `EventOccurrenceAnchor`, `EventWindowOutcome` and `TimeToEventOutcome` with a `FactSlot(fact_type, where)`. It requires event-kind claims, rejects unknown fact/location at staging, registers retention for exact streams, and distinguishes an observed empty event window from incomplete history. Layer 0 §4.1/§4.3/§4.4 (`layer0_runtime_spec.md`) likewise identifies an event history stream by exact `(fact_type, Location)` and stages `HistoryViewRequirement` only for a registered stream. Layer 1 §3 (`layer1_substrate_spec.md`) requires the typed producer to supply event `where`; `casa` is reserved for intrinsically house-wide events. Layer 7 §6 (`layer7_extensions_spec.md`) gives each extension instance exact state claims but describes its event claims only as type claims.

Layer 0's producer composition declares exact `(fact_type, Location, owner_id)` claims for **statically addressable state** producers. Event producers have exclusive `FactTypeClaim(fact_type_pattern, owner_id, emission_kind="event")`, which proves type ownership and persistence kind but contains no Location or instance identity. `runtime/producer_staging.py` follows this contract: `ComposedFactProducers` exposes `type_claims` and `state_claims`; `compose_fact_producers()` validates exact state locations only. A registered Room/Zone says that the place exists, not that a given event owner can emit that event there. Core event claims are reserved even when no corresponding configured emitter exists. An extension event claim can belong to several instances with distinct locations, but the present composition has no exact event stream claim for them.

Consequently, resolving `FactSlot("actuator.correction", Location("room", room_id="kitchen"))` from its event `FactTypeClaim` plus a registered kitchen would silently assert a valid source even if no Layer-5 correction producer is staged there. It would also make a removed/relocated producer invisible to Layer 0 §4.7's dependency index. The state-only `resolve_state_fact_slot()` correctly rejects an event type and must remain so.

## Specification question

For Layer-3 event `FactSlot` staging and Layer-0 `HistoryViewRequirement` admission, what exact owner-staged declaration proves that `(fact_type, Location)` is a registered event stream? Should the composed generation add an explicit exact event-source inventory (including owner and instance/scope, with rules for dynamic event producers), or is an exclusive event `FactTypeClaim` plus registered Location intentionally sufficient? If the latter, define how source-specific legal scope and producer removal/relocation are validated and reflected in composed impact. Until this is resolved, event anchors/outcomes cannot be admitted as fully validated bindings from current producer metadata.

No code, tests, mutation run, planning edit or commit in this research follow-up. The next feasible implementation depends on the answer: compose owner-staged exact event claims and resolve them at Layer-3 staging, or implement the explicitly approved broader type-claim policy with scope and impact rules.
