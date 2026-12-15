# Heima v3 — Layer 2: Registries

**Status:** Defined V3 contract. Not implemented.
**Layer:** 2 of 8. Builds on Layer 1 (`docs/specs/v3/layer1_substrate_spec.md` — `HouseFact`,
`Provenance`, `Location`, `Zone`, `EvidenceValue`) and Layer 0 (`docs/specs/v3/layer0_runtime_spec.md`
— `Window`, `FactSource`, Persistence). This document does not restate either contract; it assumes the
reader has them, since all three are the same v3 architecture and Layer 2 does not exist without
them.

This document is self-contained with respect to Heima's v2 specs: it defines what Layer 2 is and
does without assuming the reader has read them.

## Normative precedence

This document defines the current V3 Layer-2 design contract. Open corrections are tracked in
the CA4 backlog; runtime implementation is a separate phase. When implemented, if code and
spec diverge, the divergence must be resolved explicitly — code is a
reference implementation, not the source of truth.

---

## 1. Purpose

Layer 2 is where raw Home Assistant data becomes `HouseFact`s, and where several `HouseFact`s
become one derived `HouseFact`. Three concepts:

1. **`Sensor`** — registers exactly one HA read binding as exactly one `fact_type` at exactly one
   `Location`, with an `Interpretation` that turns the raw value from that binding into a typed
   `HouseFact.value`.
2. **`FusionRule`** — how N facts (`Sensor`-produced, or produced by another `FusionRule` — §5.6)
   become one derived `HouseFact`, via one of five closed strategies.
3. **`Actuator`** — an inventory record of a commandable entity. Never itself a fact producer, never
   itself a command.

Layer 2 collapses **9 independently-invented entity-list mechanisms** found in the current codebase
(`occupancy_sources`, `learning_sources`, room `signals`, `house_signal_entities`,
`media_active_entities`, `sleep_charging_entities`, `work_activity_entities`,
`context_signal_entities`, and `ExternalContext`'s `{slot: entity_id}` mapping) into one registry —
each becomes a `Sensor` record distinguished by `fact_type`, not a separately-validated, separately
selected list with its own admin-panel section.

### 1.1 V3 clean-start cutover

This is a design derivation, **not a migration contract**. V3 does not import or translate any V2
entity list, configuration, `HouseFact`/event history, runtime checkpoint, or learned model. A V3
installation starts with new, explicit registry configuration and empty fact and learning stores. An
operator must explicitly create or reset that V3 configuration; implementation must never overwrite
V2 options in place or silently synthesize `Sensor`, `FusionRule`, `Actuator`, or `Zone` records.

An exported V2 artifact may be retained outside V3 as rollback/reference material, but no V3 runtime
path may read, bind, interpret, or derive state from it. This deliberately removes compatibility
branches and data conversion from both bootstrap and the cycle hot path. The exact user-interface
mechanism for the explicit cutover belongs to Layer 8; its outcome is always the same clean V3 state.

## 2. Scope

Layer 2 is responsible for:
- `Sensor`, `ReadBinding`, and `Interpretation` — which HA entity/state/attribute/calendar slot Heima
  reads, and how that raw input becomes a typed `HouseFact.value`;
- `FusionRule` and its five strategies — how multiple facts combine into one derived fact, which of
  Layer 1's confidence functions (§4.2 of the Layer 1 spec) each strategy uses, and the
  registration-time ordering that lets a `FusionRule` consume another `FusionRule`'s output (§5.6);
- the separate, core-owned formula registry `FormulaStrategy` (one of the five) points into;
- `Actuator` — the commandable-entity inventory;
- the `Room` registry (§2.6) — the place records that `Location(room=...)`, `Zone`, and `Topology`
  reference.

Layer 2 is **not** responsible for:
- the `HouseFact`/`Provenance` shape, or the confidence/availability rules that govern them — those
  are Layer 1's; Layer 2 only decides *which* rule applies to *which* producer, per Layer 1's own
  boundary (Layer 1 §4.2: "Layer 1 has no visibility into [what's being combined]... Layer 2 [does]").
- storage, timing, or provenance mechanics — Layer 0's, unchanged, consumed as-is.
- issuing commands to an `Actuator` — that is a Reaction's job (Layer 5); an `Actuator` record here is
  inventory only, never itself a command.
- semantic resolution that reads `Sensor`/`FusionRule` output (Layer 4) or policy that acts on it (Layer 5).

### 2.1 Extension boundary and non-goals

- Extension or other non-core registration of `Interpretation`, `FusionStrategy`, or `RegisteredFormula`. These are
  closed, core-owned semantic registries in V3, not a deferred extension API: a future general mechanism
  enters the core only with a new specification version, validator, reload-impact semantics, and
  acceptance coverage. This preserves the hot-path guarantees for value shape, availability,
  confidence, DAG ordering, and failure handling rather than exposing an immature compatibility
  contract to arbitrary callables.
- A Layer-7 extension may instead be a fact producer, staged as a third producer kind in the Layer-2
  generation beside `Sensor` and `FusionRule` (Layer 7 §4): it declares `ext.*` claims and produces
  ordinary `HouseFact`s under the Layer 0/1 contracts, outside the evaluation cycle. Its facts may feed
  the existing closed strategies through ordinary bindings; its input-to-output edge is a
  previous-cycle edge (§5.6). It cannot alter their union, register a formula, or dynamically import
  code into a Sensor/Fusion execution path. Layer 7 defines how such a producer is invoked; this
  Layer-2 boundary defines only what it cannot extend.
- Redesigning Home Assistant's device inventory — `device_id` references it and Layer 2 does not
  own it. The `Room` registry is Layer 2's own (§2.6); HA areas are only linked to it.

### 2.2 Performance contract — no blocking I/O on the hot path

Every execution point this layer introduces runs on the engine's hot, same-cycle path: a `Sensor`'s
`Interpretation` decoding raw input already extracted by its `ReadBinding` (§3.1/§4), a
`FusionRule`'s strategy combining current facts (§5.1), and specifically `RegisteredFormula.compute`
(§5.3) — the one place in this layer where
control passes to an arbitrary core-team-authored `Callable`, not a closed strategy the engine
evaluates itself. All three must be pure, synchronous, and bounded: no network calls, no disk reads,
no blocking waits of any kind. Any input a decoder/strategy/formula needs must already be present in
the `HouseFact`s and registry data handed to it — never fetched fresh at evaluation time.

This restates architecture invariant #2 (no blocking I/O on the hot path) explicitly for this layer's
own execution points, rather than leaving it assumed. It matters most for `RegisteredFormula.compute`
specifically: its result type (`FormulaResult | None`, §5.3) makes confidence handling explicit but
does not itself prevent a slow or blocking implementation — nothing in the type system enforces this, so
it is a normative constraint on every registration, verified by code review at registration time, not
something a runtime check can generally guarantee.

### 2.3 Composition-time uniqueness: one state producer per `(fact_type, Location)`

**Resolved 2026-09-05; widened 2026-09-09.** Every state `(fact_type, Location)` pair has exactly one
producer across the composed system — a `Sensor` or a `FusionRule` here, never both, and never two of
either. This is what makes
`FactRef` addressing (§5) well-defined in the first place: "the current `HouseFact` for this
`fact_type` at this `Location`" presupposes there is exactly one such producer to ask. §5.6's
registration-time topological sort presupposes the same thing when it builds an edge from A to B
"whenever A's `produces`/`where` matches one of B's `inputs`" — an ambiguous match (two producers
both claiming the same pair) would make the dependency graph itself ill-defined, not merely an
awkward configuration.

A registration (`Sensor.fact_type`/`Sensor.where`, or `FusionRule.produces`/`FusionRule.where`) that
collides with an already-registered state producer's `(fact_type, Location)` is rejected at
composition time, loudly, never silently accepted — the same discipline §5.6 already applies to
`FusionRule` dependency cycles. Layer 2 contributes its static state claims to Layer 0 §4's bootstrap
`FactTypeClaim`/global producer pass; it also rejects a fact type owned by another layer's claim, such
as Layer 0's reserved `manual_hold.lifecycle` event claim. This is a startup/configuration lookup only, never an
evaluation-path lookup.

**Fact value contracts (CA4-153).** The same pass derives the Layer-1 `FactValueContract` of every
Layer-2 state claim, in the Fusion DAG's topological order so that each input's contract exists
before its consumer is validated: a `Sensor` from its interpretation (a `MappingInterpretation`'s
output set is its mapped values plus its `default` unless `NO_DEFAULT`: a non-empty subset of
`{True, False}` gives `boolean`, only distinct non-empty strings give `categorical` with those values
in canonical order, and any other set, including `None`, a number, an object or a mix of booleans and
strings, is rejected at staging (CA4-154); `NumericInterpretation` and `BucketInterpretation` to `numeric` with
`unit_contract.canonical_unit`, a bucket to `categorical` with its bucket labels;
`CalendarInterpretation` to `categorical` with its classifier's categories in canonical order,
CA4-157); a core-derived producer (Person evidence, solar facts, `quiet_hours.active`) from its core
registration, and `household.*` from its §2.9 structured schema (CA4-155); a non-Formula `FusionRule` from its strategy (`WeightedQuorumStrategy` and
`UnanimityStrategy` produce `boolean`; `DirectStrategy` keeps its one input's contract;
`PrecedenceStrategy` requires all inputs to share one contract and keeps it; no strategy accepts a
`structured` input); a `FormulaStrategy` from the
`output_contract` its validator returns (§5.3). Staging rejects a binding whose consumer contract
differs, and these contracts are what Layer 0 §4.7 compares for "changed value type, unit or
vocabulary".

That pass also resolves each producer `Location` before it is admitted: `scope="room"` must name a
registered room; every id in `scope="rooms"` must name a registered room; and `scope="zone"` must name
a registered Zone. Zone, `ZoneRoleBinding` and Topology registration perform their own Room-registry
or Zone reference resolution under Layer 1 §6, §6.1 and §7, in the same staged generation. Thus construction may remain free of registry ordering, but no unknown spatial
reference can reach a running `Sensor` or `FusionRule`.

`Sensor.sensor_id` is unique among Sensors and `FusionRule.fusion_id` is unique among FusionRules
within a candidate generation. Registry-id uniqueness is checked independently of output-claim
uniqueness: two records cannot share an id even if they claim different facts.

`Sensor` and `FusionRule` produce only `state` facts. Event facts are emitted only by the owning
subsystem declared in Layer 0 §4; they are not `FactRef` inputs and cannot be recreated through a
generic Sensor or Fusion registration.

### 2.4 Numeric and cardinality validation

All static numeric and cardinality constraints are checked when a `Sensor`, `FusionRule`, or
`RegisteredFormula` is registered. An invalid registration is rejected loudly before it can enter the
hot evaluation path; it is never normalized, clamped, or allowed to fail unpredictably later. Every
quantitative number below must be a non-boolean `int` or finite `float` (`NaN` and either infinity are
invalid); a `bool` is accepted only where the field is explicitly boolean. This applies equally to
numeric formula results and payload fields validated by a formula compiler, while preserving boolean
fact values as valid `EvidenceValue`s. Every value that becomes a fact payload, including a formula
result, additionally obeys Layer 1's numeric domain (Layer 1 §3), so an integer must lie within
`[-(2**53 - 1), 2**53 - 1]`; configuration numbers keep only the constraints of their own contract.

- `Sensor.reliability` is in `[0.0, 1.0]`.
- A `Sensor` whose fact type is exactly `occupancy.evidence.<kind>.<sensor_id>` at a room or at
  `casa`, declares a non-empty
  `physical_evidence_admission` and `correlation_group`; the suffix equals that Sensor's stable
  `sensor_id`. Every other Sensor leaves both fields `None`. These are explicit per-reading choices:
  no HA device class, entity category, or `reliability` value supplies an implicit default.
  Such a Sensor may also declare `physical_evidence_vacancy` (CA4-204): `None` stages as
  `"required"`; `"sufficient"` is an explicit per-reading choice that no HA device class, entity
  category, admission or `reliability` value implies. Every other Sensor leaves it `None`. A
  person-evidence `<kind>` is valid only when the registered interpretation maps an explicit person
  classification; generic movement, unknown-object, and another object classification are not
  person evidence.
- Every static value that an interpretation can emit passes Layer 1's pure
  `validate_house_fact_value` during staging: every `MappingInterpretation.mapping` value and its
  `default` unless it is `NO_DEFAULT`, every `Bucket.label`, and every `KeywordClassifier` category
  key. A generation with an oversized, over-nested, non-finite, or otherwise invalid would-be
  `HouseFact.value` is rejected before reload. `NumericInterpretation` and formula result values are
  necessarily dynamic and retain their explicit runtime validation; formula *configuration* remains
  governed by its separate §5.3 configuration contract.
- A `BucketInterpretation` has at least one `Bucket`; every numeric `upper_bound` is finite and
  strictly greater than the preceding numeric bound; `upper_bound=None` occurs exactly once and only
  on the final bucket. This makes the vocabulary ordered and total over the real line.
- `CalendarWindowReadBinding` pairs only with `CalendarInterpretation`, and
  `CalendarInterpretation` pairs only with `CalendarWindowReadBinding`. `StateReadBinding` and
  `AttributeReadBinding` pair only with `MappingInterpretation`, `NumericInterpretation`, or
  `BucketInterpretation`. These are staging-time type-shape checks, not runtime guesses (§4).
- `Actuator.actuator_id` is unique and stable within the generation, and every HA `entity_id` belongs
  to exactly one `Actuator`. The same entity may independently back any number of `Sensor`s: reading
  and commanding are distinct roles. If `opening_id` is set, it resolves in the candidate `Topology`
  to an opening that is not a `passage` (nothing to operate; Layer 1 §7, CA4-104) and `where` is exactly `Location(scope="room", room_id=<Opening.room_id>)`; when it is absent, no
  opening relation is implied or required. `device_id` is intentionally not unique.
- Every `FusionRule.inputs` tuple is non-empty and has no repeated logical `FactRef` key
  `(fact_type, where, previous_cycle)`. `DirectStrategy`'s existing exact-one rule remains
  stricter where it applies. A current-cycle self-reference and an explicitly permitted
  `previous_cycle` self-reference are distinct observations only for a FormulaStrategy that
  authorizes that self-memory (§5.8); repeating either exact reference is rejected. The same
  producer may remain an input to several different FusionRules.
- `UnanimityStrategy.min_available` is an integer (not `bool`) in `[1, len(inputs)]`.
- For `WeightedQuorumStrategy`, every explicit weight is finite and strictly positive. Negative or
  zero weights are invalid: a weight expresses the amount of evidence a `True` vote contributes, not
  an inverse correlation or a counter-vote. The latter must be normalized into a semantically oriented
  fact before fusion, or expressed by `FormulaStrategy`. `threshold` is finite and in
  `(0, total_configured_weight]`; `min_available_weight` is finite and in
  `[0, total_configured_weight]`, where an input omitted from `weights` contributes its default 1.0.
- `RegisteredFormula.min_inputs` is an integer (not `bool`) in `[1, len(owning FusionRule.inputs)]`.
  For `confidence_mode="continuous"`, `scale` is finite and `> 0` and `floor` is finite and in
  `[0.0, 1.0]`; the other two modes prohibit both fields. The mode-specific result validation in §5.3
  remains the runtime guard for formula-produced values.
- `physical_evidence.weighted_evidence` requires a configuration payload that compiles to a
  `PhysicalEvidenceWeightedConfig`. The environmental solar-incidence and
  humidity-ratio formulas and the generic `numeric.hysteresis_condition.v1` and
  `numeric.difference.v1` formulas have their own closed compiled configurations in
  §5.3; every other formula's configuration follows the one rule of §5.3 (`configuration=None`
  unless its own core registration declares another closed compiled type). The physical-evidence
  formula's
  bindings contain every input index except the room shape's self input (§5.3) exactly once, in
  `[0, len(inputs))`; both weights are finite,
  `true_weight > 0`, `false_weight >= 0`, and a `required_for_false` binding or a binding whose
  input resolves to `vacancy="sufficient"` has `false_weight > 0`. `true_threshold` is in `(0, sum(true_weight)]` and `false_threshold` is in
  `(0, sum(false_weight)]` across the bindings. Bindings resolved to the same `correlation_group`
  have the same role, admission, vacancy, weights, and `required_for_false` setting, so one group has one
  unambiguous effective vote profile. When the owning rule's effective true dwell is zero, every solely
  `corroborating` group's maximum possible true contribution is strictly below `true_threshold`; it
  therefore needs another independent group. A corroborating group may reach the threshold alone
  only through an owning, explicitly positive true confirmation dwell (`Window` or `Stability`).
- When `FusionRule.stability` is `Stability`, `unavailable_grace` is either `None` or a positive
  `Window`; it is invalid on a plain symmetric `Window` because that shape has no availability policy.

### 2.5 Atomic configuration reload

**Resolved 2026-09-09.** A registry reload is one immutable `RegistryGeneration`, never a sequence of
live unregister/register calls. Staging happens outside evaluation and constructs candidate Room
(including its `floor` and `enclosure` attributes), Zone, `ZoneRoleBinding`, Topology, `Person`, declared-context calendar sources and guest-stay defaults (§2.9), Sensor, FusionRule, Actuator, formula, producer-claim, and `previous_cycle` declarations.
Before it can replace the active generation, one complete validation pass resolves every spatial
reference and checks §2.3 producer uniqueness, fact ownership, numeric/cardinality constraints,
formula availability and binding validation (§5.3), Fusion DAG order, and §5.7 source/destination
coverage against the candidate Zone memberships. Any failure rejects the whole candidate and leaves
the active generation untouched.

On success, the candidate's canonical definitions, full definition fingerprints, and per-producer
**execution semantic fingerprints** become part of one composed configuration generation (Layer 0
§4.7): its durable manifest is the activation, carries `effective_at`, and every layer swaps its
active pointer together, only between cycles. The same staging pass contributes Layer 2's producer
claims and Actuator channels to the cross-layer dependency index, so an edit that breaks a
downstream consumer requires the administrator's confirmation of the impact record before commit. A semantic fingerprint is derived
once, after all candidate references are resolved, from exactly the fields that can affect a producer's
value, availability, confidence, provenance semantics, temporal behavior, or spatial coverage. It is
not calculated in an evaluation cycle. The active generation already holds the equivalent fingerprints,
so candidate-vs-active comparison is one staging-time traversal of registrations and dependency edges;
pointer selection in the hot path remains O(1).

A full definition fingerprint still records any configuration change for audit, including display-only
metadata. A semantic fingerprint deliberately excludes such metadata: changing a display name is not a
reason to reset dwell/grace state, invalidate prior-cycle memory, or force a fact write. The
`FactSource.configuration_fingerprint` carried by a producer is its resolved execution semantic
fingerprint, not an installation-wide generation hash; persisted generation metadata retains the full
definition fingerprint when audit needs the complete administrative configuration.

**Core producers are versioned like formulas (CA4-158).** A core-derived producer that is not an
ordinary `Sensor` or `FusionRule` carries a stable `core_producer_id` and a core-maintained semantic
`implementation_version` (same rule as `FormulaImplementationVersion`, §5.3: any change of rule,
core constant or failure semantics that can alter value or availability bumps it). Its execution
semantic fingerprint is SHA-256 over RFC-8785 canonical JSON of `[core_producer_id,
implementation_version, schema_id, inputs]`, where `schema_id` is its `FactValueContract`'s schema
(or `null` for a non-structured contract) and `inputs` are exactly the staged configuration fields
listed for that producer (§2.8.1, §2.9). Runtime data such as panel declarations and calendar
windows never enter it; diagnostic-only and presentation fields never do either.

The reload computes a direct-and-transitive **impact set** from those staging-time comparisons. A
producer is directly impacted when it is added, removed, relocated, or its execution semantic
fingerprint differs; this includes a changed Sensor binding/interpretation/unit contract/
source-age gate/numeric bounds/reliability, a changed
FusionRule inputs/strategy/formula configuration/stability, a Zone membership change affecting its
scope or coverage, and a changed resolved formula `(formula_id, implementation_version)` or resolved formula plan.
A `FormulaStrategy` rule's execution fingerprint includes the canonical form of its
`ResolvedFormulaPlan`, which records everything its validator read (an input Sensor's
`physical_evidence_admission`, `physical_evidence_vacancy` and `correlation_group`, a Topology
fingerprint): changing those staged
values impacts the rule even when the source Sensor's own fingerprint is unchanged (CA4-162). Every
FusionRule dependent of an impacted producer is then impacted transitively through current-cycle
`FactRef`s. Validated prior-cycle self-memory has no cross-producer dependent edge; the impacted rule's
own snapshot key is invalidated by the cutover action below. The following actions are mandatory only
for that set:

- reset each impacted `FusionRule`'s ephemeral `Stability` pending transition and availability grace;
- invalidate the output `FactIdentityKey` of every impacted producer in Layer 0's
  `PreviousCycleSnapshot`, so any first new-generation `previous_cycle` read of changed semantics is
  `available=False` rather than memory computed under the old generation;
- re-evaluate and force-write each retained impacted producer even when its value is unchanged, with
  its new `FactSource.configuration_fingerprint` so write-on-change and audit see the semantic change;
- emit one terminal `available=False` state fact for each removed or relocated producer claim, so no
  old current value remains visible under an address no new producer owns. That fact carries the
  removed producer's `FactSource` with its last execution semantic `configuration_fingerprint` from
  the predecessor generation, so attribution stays with the producer that owned the address (Layer 0
  §4.7). It is written once, in the first cycle under the new generation, with that cycle's instant
  and `correlation_id`; no producer of the new generation owns it (CA4-186). After a restart before that
  cycle, Layer 0 §4.7 bootstrap orphan reconciliation writes it (CA4-187).

Rules outside the impact set retain their pending stability and prior-cycle memory. An Actuator with a
changed **execution semantic** fingerprint is handled in the same transaction:
`power_recovery_policy="never"` removes its per-channel recovery snapshots; otherwise each is
usable only when the candidate Actuator semantic fingerprint and recovery policy match the
snapshot's recorded values. A mismatch
discards that snapshot rather than reconciling an intent under changed capabilities or policy; display-only
Actuator metadata does neither. An Actuator's execution semantic fingerprint includes its HA
`entity_id`, so a changed `entity_id` for the same stable `actuator_id` is a mismatch under this
rule, and a removed Actuator or channel leaves no candidate entry, which Layer 0 §7.4 treats the
same way. Either case therefore deletes the old endpoint's per-channel snapshots; they are never
migrated to another HA endpoint merely because the logical id stayed the same.
Layer 0 receives this resolved policy/fingerprint delta, and the frozen `RecoveryObservationSet`
(Actuator channels with `power_recovery_policy` other than `"never"` plus Sensors declared
`recovery_observation`, Layer 0 §7.1), at composition commit; it never queries Layer 2’s live
registry during recovery. Staging rejects a second `"power_evidence"` Sensor, or one that is not a
boolean state Sensor at casa.

---

### 2.6 `Room` registry

A room is the place record that `Location(room=...)`, `Zone` membership and `Topology` reference.
It is staged with the rest of the registry generation (§2.5).

```python
@dataclass(frozen=True)
class Room:
    room_id: str                     # stable Heima identity used by Location(room=...); never changes
    ha_area_id: str | None           # linked HA area: default name, floor suggestion, entity discovery
    display_name: str | None         # None -> the linked HA area's current name; required without an area
    floor: int                       # stored in Heima; suggested from the area's HA floor level
    enclosure: Literal["interior", "exterior"] = "interior"
```

- **Semantic attributes are stored, never read live.** `floor` and `enclosure` drive `Topology`
  (`floor_by_room`, `enclosure_by_room`), thermal-envelope membership and exposure (Layer 1 §6.1,
  §7). They are stored in Heima so that moving an area in HA can never change Heima's behavior
  without a commit, impact preview and history. The area's HA floor `level` is only a suggestion
  when the room is created.
- **The name is presentation (§2.7).** With `display_name=None` the panel, templates and published
  entities show the linked HA area's current name, read at render time; an explicit
  `display_name` replaces it. A room without an area requires a non-empty `display_name`.
- **One room per HA area.** `ha_area_id` is unique among rooms, so entity discovery by area is
  never ambiguous.
- **Fingerprints.** The semantic fingerprint is `(room_id, floor, enclosure)`; `display_name` and
  `ha_area_id` are metadata, so changing them invalidates no dependent.
- **Validation** rejects an empty or duplicate `room_id`, a duplicate `ha_area_id`, an
  `ha_area_id` absent from HA's area registry at staging, and a missing name without an area.
  Removing a room is a configuration edit whose impact record lists every dependent (Sensors,
  Actuators, openings, zones, semantic resolvers, Reactions).

#### 2.6.1 Core-generated room occupancy (CA4-196)

A room's physical occupancy is a consequence of the evidence Sensors registered in it, not an
administrator's rule. The core derives the one producer of `occupancy.physical` at each Room at
staging, like casa occupancy (§2.8.2); it changes only with a commit that changes its inputs. An
administrator-authored `FusionRule` that produces `occupancy.physical` at a room is rejected
(`conflict`), and every `fusion_id` that starts with `room_occupancy.` is reserved for the generated
rules.

- **Inputs, in canonical order.** Every `occupancy.evidence.<kind>.<sensor_id>` Sensor registered at
  that Room, in `sensor_id` order, with its registered admission and correlation group. A Room
  without such a Sensor has no rule and no `occupancy.physical` claim. The last input is the rule's
  own previous-cycle self input `FactRef("occupancy.physical", <room>, previous_cycle=True)` (§5.8,
  CA4-204); it has no binding and no other input is `previous_cycle`.
- **Formula and bindings.** The rule has `fusion_id` `room_occupancy.<room_id>` and uses
  `physical_evidence.weighted_evidence` in its room shape (§5.3) with `true_threshold=1`. An
  `immediate` Sensor is `primary` with `true_weight=1`; a `corroborating` Sensor is `supporting` with
  `true_weight=0.5`, so two independent corroborating groups confirm and one cannot. Every binding
  has `false_weight=1` and `required_for_false=true`, so without a `sufficient` group the room reads
  empty only when every evidence group reads empty. A group's vacancy is its Sensors'
  `physical_evidence_vacancy` (CA4-204): one available `False` from a `sufficient` group makes the
  room empty when no group reads `True` and none is conflicted (§5.3 step 2), also while another
  group is unavailable. A Sensor that detects a still person (for example an mmWave presence sensor)
  may be `sufficient`; a PIR, which misses one, stays `required`. `false_threshold` is the sum, over correlation groups, of the lowest
  `reliability` among the group's Sensors, capped at `1`: a group's `False` vote carries at least
  that confidence (§5.3), so the threshold is reached exactly when every group votes `False`, also
  with a Sensor whose `reliability` is below `1`.
- **Stability.** Default `Stability(to_true=None, to_false=Window(seconds=120))`, the physical room
  occupancy default (§4). The administrator may edit this `stability` on the generated rule and
  nothing else; a commit that changes the inputs keeps the edited `stability`. The edit is a
  `replace` of the generated rule (Layer 8 §6.2 "Core-generated objects", CA4-203).
- **Continuation (CA4-204).** When the available evidence neither confirms nor clears the room (a
  group is unavailable, or a vote below the thresholds disagrees, for example a corroborating
  `True` against a `sufficient` `False`), the rule keeps its previous committed value, marked
  continued (§5.3 step 3). An unavailable Sensor therefore never erases what the room knew, and the
  next confirmed change remains an observable transition for Layer 5 `state_transition`. A continued
  value equals the committed one, so it arms no dwell. A conflicted group, or no available evidence
  group, still yields `available=False`; without an available previous value (the first cycle, an
  unclean restart, §5.8) the result stays `available=False` until the evidence concludes. A
  continued result is never a learning label (Layer 4 §9.1, Layer 3 §4.4.1).
- **No confirming input.** The core generates the rule only when its derived true weights sum to at
  least `true_threshold` (§2.4) and its `false_threshold` is positive: at least one `immediate` Sensor
  or two independent corroborating groups, and at least one Sensor with positive `reliability`.
  Otherwise (for example one corroborating Sensor) the Room has no rule and no `occupancy.physical`
  claim; a staging diagnostic names its evidence Sensors and the missing confirmation. Such a Room
  is not an input of the casa rule (§2.8.2).
- **Fingerprint and impact.** The generated rule's fingerprint is the ordinary `FusionRule` one over
  its derived inputs, bindings and `stability`. Adding or removing an evidence Sensor of the Room
  changes it; adding the first confirming Sensor adds a producer, removing the last one removes it
  (Layer 4 §4.2 terminal fact). Its facts carry `FactSource(kind="analyzer",
  source_id="room_occupancy.<room_id>", ...)` like every `FusionRule` output.

#### 2.6.2 Evidence Sensor health diagnostics (CA4-204)

For every `occupancy.evidence.<kind>.<sensor_id>` Sensor, Layer 2 exposes two read-only
diagnostic ratios over the retained complete observation span of Layer 0 §4.4, computed on demand
in the slow path, never in a cycle:

- **Unavailable share:** the time the Sensor's fact was `available=False`, divided by the span.
- **Disagreement share:** the time its available value differed from the available
  `occupancy.physical` of its Location (the Room rule, or the casa rule for a casa Sensor),
  divided by the time both were available. A Sensor that always contradicts its room, such as a
  stuck reading, has a high share.

The Room rule additionally exposes its continued share: the time its committed value was
continued (§5.3 step 3), divided by its available time. The ratios carry no threshold, alarm or
time window of their own and change no fact, rule or decision; Layer 8 §14 shows them.

#### 2.6.3 Core-generated light compensation (CA4-222)

A lux reading in a Room with lights measures those lights as well as daylight, so a hysteresis over
it can stay latched by light Heima itself switched on. The core derives, at staging, one
compensated illuminance per such Sensor, like the room occupancy rules (§2.6.1); it changes only
with a commit that changes its inputs. Every `fusion_id` that starts with `light_compensation.` is
reserved, and an administrator-authored producer of `room_signal.illuminance_compensated.<sensor_id>`
is rejected (`conflict`).

- **Qualifying Sensor.** A `Sensor` at a `Location(scope="room")` of any `enclosure` whose staged
  value contract is `numeric` with canonical unit `lx` (identified by that contract, never by its
  fact-type name), when the same Room has at least one registered channel with
  `channel_kind="light"` whose observable-state contract declares a `power` facet, on an Actuator
  at that Room, whatever its `actuator_role`. A `casa` lux Sensor never qualifies. Each qualifying
  Sensor gets its own rule: several lux Sensors in one Room see the lights differently, and a
  consumer binds the compensated fact of the Sensor it means.
- **Rule.** `fusion_id` `light_compensation.<sensor_id>`, `FormulaStrategy`
  `illuminance.light_compensation.v1` (§5.3), `produces`
  `room_signal.illuminance_compensated.<sensor_id>` at the Room, `stability=None`. Inputs in
  canonical order: the Sensor's fact, then every qualifying light channel of the Room as a channel
  input (§5.3 "Channel inputs") in `(actuator_id, controlled_channel)` order, then the rule's own
  previous-cycle self input. Its serving role names the derived Layer-3 light-contribution instance
  of the same Sensor (Layer 3 §4.1.3, §4.8); the adopted revision comes from the Layer-2 serving
  adoption chain (Layer 3 §4.9).
- **Editable field.** The administrator may edit only the configuration's `ceiling_lx` (§5.3), with
  a `replace` of the generated rule (Layer 8 §6.2 "Core-generated objects", CA4-203); a commit that
  changes the inputs keeps it. It is `None` until the initial adoption sets it (Layer 3 §4.9). The
  seed (no compensation) and the channel set are not editable: a light the Sensor does not see is
  learned with a contribution near zero.
- **Fingerprint and impact.** The ordinary `FusionRule` fingerprint over derived inputs and
  configuration. Adding or removing a qualifying light channel changes it; removing the Sensor or
  the last light channel removes the rule and its claim, and its consumers follow Layer 0 §4.7.
  The adopted serving revision is not part of any fingerprint (§5.3 "Serving roles").

### 2.7 Presentation names

One rule governs the name of every object shown to people: `Room`, `Zone` (Layer 1 §6), `Opening`
(Layer 1 §7), `Sensor`, `Actuator` and Reaction (Layer 5 §4.2).

- **Field.** Each has `display_name`, presentation metadata excluded from every semantic
  fingerprint: changing it invalidates no dependent and resets no runtime state. It is required for
  a `Zone` and optional for the others.
- **Fallback.** Without an explicit name, the effective name is either live from Home Assistant,
  read at render time (a `Room` from its linked area; a `Sensor` or `Actuator` from its HA entity's
  current name), or composed from closed fields through translation keys (an `Opening` from type,
  orientation and room; a Reaction from its descriptor label and subject).
- **Length.** An explicit name is non-empty after trimming and at most 64 Unicode characters after
  NFC normalization; staging rejects a longer one. Renderers still truncate any longer live name
  (Layer 6 §8.1).
- **Uniqueness.** Effective names are unique per kind within a scope: globally for `Room`, `Zone`
  and Reaction; within the same `Location` for `Sensor` and `Actuator`; within the owning room for
  `Opening`. Comparison trims, applies Unicode NFC and case-folds; a composed name is compared as
  rendered in every shipped locale. Staging rejects a collision between explicit or composed names;
  a composed name that would collide needs an explicit `display_name`. A live Home Assistant name
  is outside Heima's control and may change after staging, so it is not checked (HA itself keeps
  area names unique).
- **Referenced components (CA4-163).** A component of a composed name that refers to another object
  is compared by that object's stable id and rendered with its effective name. An `Opening` renders
  as its translated type and orientation plus the owning room's effective name, read at render time
  (`display_name`, else the live HA area name), never the room id; its collision key, in every
  shipped locale, is `(translated type, translated orientation, room_id)`. A Reaction's composed name
  renders the descriptor label plus the subject's effective name, and its collision key is
  `(translated descriptor label, subject LocationKey)`, the label being the core translation key
`reaction_descriptor.<reaction_descriptor_id>.label` (Layer 8 §12, CA4-164). A core upgrade that
changes a label and creates a collision only of presentation at restage (for example with an
explicit `display_name`) yields a diagnostic to resolve with an explicit name; it never invalidates
the object, since a name carries no semantics. The check therefore never depends on a live
  name: renaming an HA area changes what is shown, never a collision result or a fingerprint, and a
  restage from archive gives the same result.
- **Person.** A `Person` (§2.8) has no `display_name`: its name is always the HA person's
  current name, read at render time, and is never checked for uniqueness by Heima.
- **Validation** of a name runs at the owning layer's staging, so the Layer-8 change set reports a
  collision next to the edited field (Layer 8 §6.2).

### 2.8 `Person` registry

A `Person` is the classification Heima adds to one Home Assistant `person`. Heima keeps no person
directory of its own: identity, name and device trackers stay in Home Assistant, and Heima stores
only what decides authority and household membership. It is staged with the rest of the registry
generation (§2.5).

```python
@dataclass(frozen=True)
class Person:
    ha_person_id: str                              # HA person storage id; stable; never the entity_id
    household_role: Literal["resident", "guest"]
    ha_user_id: str | None                         # stored link to the person's HA user, if any
```

- **Only classified persons count.** An HA person without a `Person` is ignored by every household
  concept. An HA user that no `Person` links to (a shared guest-room tablet, a wall panel) is a
  device account: `household_role="none"` (Layer 0 §5). A guest is never a resident: no recipient
  link, consent authority, panel role or actor axis turns a `guest` into a `resident`.
- **Semantic attributes are stored, never read live.** `household_role` and `ha_user_id` decide
  authority (Layer 0 §5, Layer 5 §7.1.1, Layer 8 §4), so changing who is a resident always takes a
  Heima commit with impact preview and history, as for `Room` (§2.6). At staging the panel suggests
  `ha_user_id` from the HA person's linked user. If HA later links the person to a different user,
  unlinks it or deletes the person, a diagnostic names the drift; the stored values stay in force
  until an administrator commits a change. The HA administrator flag is never stored here: it is an
  independent axis read from HA at each authenticated boundary.
- **The name is presentation (§2.7).** The effective name is the HA person's current name, read at
  render time.
- **Fingerprints.** The semantic fingerprint is `(ha_person_id, household_role, ha_user_id)`.
- **Validation** rejects an empty or duplicate `ha_person_id`, a duplicate non-null `ha_user_id`,
  an `ha_person_id` absent from HA's person registry at staging, and an `ha_user_id` absent from HA's
  user registry at staging.
- **Dependents.** Layer-6 recipients (Layer 6 §5.1), `HouseholdConsentAuthority` (Layer 5
  §7.1.1) and the person-derived producers of §2.8.1 reference `ha_person_id`. Removing or reclassifying a referenced `Person` is a
  configuration edit whose impact record lists them; a Person still in `HouseholdConsentAuthority`
  must first be removed from it through Layer 5's immediate authority command (Layer 5 §7.1.1,
  CA4-136), otherwise staging rejects the edit.

#### 2.8.1 Person-derived evidence and household presence (CA4-120)

The core derives these producers from the `Person` registry at staging; an administrator does not
author them, and they change only with a `Person` commit.

- **Person evidence for casa occupancy.** For each `Person`, resident or guest, one Sensor
  `occupancy.evidence.person.<ha_person_id>` at casa reads the HA person's state: `home` maps to
  `True`, `not_home` or any zone to `False`, `unknown`/`unavailable` to `available=False`. It is
  always `physical_evidence_admission="corroborating"`, with its own `correlation_group`. The core
  includes it in the generated casa occupancy rule (§2.8.2, CA4-194): a phone at home keeps the
  house from reading empty but never makes it occupied on its own.
- **Household presence evidence.** No second Sensor reads the same HA person (§3, one owner per
  readable signal path): the fact `occupancy.evidence.person.<ha_person_id>` above is the person's
  "HA person home" signal and serves both consumers. A `Person` with `household_role="resident"`
  whose HA person has at least one device tracker is **tracked**; only its fact is household
  presence evidence. A resident whose HA person has no device tracker is **untracked**: it
  contributes nothing and a diagnostic names it. A guest's fact remains casa occupancy evidence but
  never household presence evidence; the selection is by role and tracker, never by namespace.
- **Household presence.** One core-generated `FusionRule` produces the boolean
  `presence.household` at casa from the person facts of every tracked resident, with
  `WeightedQuorumStrategy(threshold=1.0)` (any resident home is `True`) and `min_available_weight`
  equal to the number of tracked residents: while a tracked resident is unavailable the result is
  `available=False`, never `False` (an unavailable resident may be home). With no tracked resident the
  core generates no rule, which §2.4 would reject for empty inputs; it keeps the
  `presence.household` claim and, at the generation's activation, emits one state fact with
  `available=False` and a diagnostic, as for a claim left without a producer (§2.5). That fixed
  producer is `core_producer_id="layer2.presence_household.untracked"`, `implementation_version="1"`,
  with fingerprint inputs `{"tracked_ha_person_ids": []}`; the list of untracked residents is
  diagnostic only and excluded (CA4-158). Its fact carries `FactSource(kind="system",
  source_id="layer2.presence_household.untracked", source_type=None, actor_type="heima",
  configuration_fingerprint=<its execution fingerprint>, route_fingerprint=None)` and the
  activating cycle's `correlation_id` (CA4-165). The first tracked resident's `Person` commit replaces it
  with the generated rule, whose fingerprint is the ordinary `FusionRule` one: the impact is the
  ordinary removal and addition of a producer. Its `stability` is a `Stability` the administrator may edit on the generated
  rule through a `replace` (Layer 8 §6.2, CA4-203) (default `Stability(to_true=Window(seconds=120), to_false=Window(seconds=600),
  unavailable_grace=Window(seconds=300))`); its non-null `to_true` is the return-confirmation dwell
  that Layer 5 requires (Layer 5 §3.2 `planned_absence_program`).
- **Untracked residents.** Household presence is computed over tracked residents only. An untracked
  resident alone at home reads as household `away` while casa occupancy is `present`: the house is
  "occupied without residents" for every consumer, which is harmless by design.

#### 2.8.2 Core-generated casa occupancy (CA4-194)

A person in any room is a person in the house, so casa occupancy is a consequence of the
registry, not an administrator's rule. The core derives the one producer of `occupancy.physical`
at casa at staging, like household presence (§2.8.1); it changes only with a commit that changes
its inputs. An administrator-authored `FusionRule` that produces `occupancy.physical` at casa is
rejected (`conflict`), and the `fusion_id` `casa_occupancy` is reserved for the generated rule.

- **Inputs, in canonical order.** (1) `occupancy.physical` of every Room that has a producer (the
  core-generated rule of §2.6.1), in `room_id` order; interior and exterior Rooms alike (Layer 4 §9.2). (2) Every casa
  `occupancy.evidence.<kind>.<sensor_id>` Sensor the administrator registered (an entrance PIR, a
  door contact), in `sensor_id` order. (3) Every core-derived person evidence fact of §2.8.1, in
  `ha_person_id` order. A Room without an `occupancy.physical` producer is not an input; a
  diagnostic names it, as for an untracked resident. No input is `previous_cycle`.
- **Formula and bindings.** The rule uses `physical_evidence.weighted_evidence` in its casa
  aggregate shape (§5.3) with `true_threshold=1` and `false_threshold=1`. Every binding has
  `false_weight=1` and `required_for_false=true`, so the house reads empty only when every
  available input reads empty. A Room input is `primary` with `true_weight=1`; the core assigns it
  `admission="immediate"` and the correlation group `room:<room_id>`, because the Room's own fusion
  has already applied its Sensors' admission and correlation. A casa evidence Sensor keeps its
  registered admission, vacancy and correlation group: `primary` with `true_weight=1` when
  `immediate`,
  `supporting` with `true_weight=0.5` when `corroborating`, so two independent corroborating
  groups confirm and one cannot. Person evidence is `supporting` with
  `true_weight=1/(2*P+1)` for `P` person inputs: all phones together stay strictly below `0.5`, so
  they never help reach the true threshold, not even with one corroborating casa Sensor. They only
  keep the house from reading empty, and the rule needs no true confirmation dwell. Room and person
  inputs have vacancy `required`; a `sufficient` casa evidence Sensor's `False` makes the house
  empty when no input reads `True` and none is conflicted (§5.3 step 2, CA4-204). The casa shape has
  no continuation: its Room inputs already continue (§2.6.1).
- **Stability.** Default `Stability(to_true=None, to_false=None,
  unavailable_grace=Window(seconds=300))`. Room inputs are already stabilized by their own rules,
  so a second dwell would only add to theirs (§5.6). The administrator may edit
  this `stability` on the generated rule and nothing else; a commit that changes the inputs keeps
  the edited `stability`. The edit is a `replace` of the generated rule (Layer 8 §6.2
  "Core-generated objects", CA4-203).
- **No confirming input.** The core generates the rule only when its derived true weights sum to at
  least `true_threshold` (§2.4): at least one Room producer, one `immediate` casa evidence Sensor, or
  enough independent corroborating weight. Otherwise (no input at all, only Person inputs, or one
  corroborating casa Sensor with Person inputs below the threshold) the house can never read
  occupied, so the core generates no rule; it keeps the `occupancy.physical` claim at casa and emits
  one `available=False` state fact at activation, as the untracked household presence producer does
  (§2.8.1), with `core_producer_id="layer2.casa_occupancy.no_input"`, `implementation_version="1"`.
  Its diagnostic names the inputs that exist but cannot confirm occupancy, or states that there is
  no input.
- **Fingerprint and impact.** The generated rule's fingerprint is the ordinary `FusionRule` one over
  its derived inputs, bindings and `stability`. Adding or removing a Room producer, a casa evidence
  Sensor or a Person changes it; the impact is the ordinary producer change for every consumer of
  `occupancy@casa` (Layer 4 §9.2). Its facts carry `FactSource(kind="analyzer",
  source_id="casa_occupancy", ...)` like every `FusionRule` output.

### 2.9 Declared household context (CA4-121)

Some household context is never observed or inferred, only declared by the household:
`household.guest_stay` (guests are staying) and `household.planned_absence` (the household plans to
be away). Each is one Layer-2 fact at casa, produced once by the core and read directly by every
consumer, like `quiet_hours.active`; no consumer reads a calendar or a panel declaration itself.

**What the two facts share is only how they are produced:**

- **Sources.** An event of the fact's calendar category, or a declaration from the Heima panel.
- **Who declares.** Residents and administrators, through Layer 8 commands checked in the backend
  (Layer 8 §13). A guest or a device account never declares; Heima publishes no HA `switch` for it,
  because any HA user could flip one.
- **Durability.** A panel declaration survives a restart.
- **Several sources.** Sources are combined by union; one active source is enough.
- **Failure.** An unreadable calendar never makes a fact `False` by default (each fact's rule below).

**Each fact has its own value contract and behavior** (below); one shared production path never
turns them into one generic value.

```python
@dataclass(frozen=True)
class DeclaredContextCalendarSource:
    fact_type: Literal["household.guest_stay", "household.planned_absence"]
    calendar_entity_ids: tuple[str, ...]   # staged calendar.* entities, unique, canonical order
    keywords: tuple[str, ...]              # this fact's own single-category KeywordClassifier

@dataclass(frozen=True)
class GuestStayDefaults:
    guest_room_ids: tuple[str, ...]        # rooms assumed for a calendar-declared stay

@dataclass(frozen=True)
class HouseholdDeclaration:
    declaration_id: str
    fact_type: Literal["household.guest_stay", "household.planned_absence"]
    start: EvidenceInstant                 # the save instant: a declaration starts now
    end: EvidenceInstant | None            # required for planned_absence, optional for guest_stay
    guest_room_ids: tuple[str, ...]        # guest_stay only, defaults to GuestStayDefaults; else empty
    declared_by: str                       # actor reference, for the declaration audit only
    revision: int
```

- **Fingerprints (CA4-158).** `household.guest_stay` is `core_producer_id="layer2.household.guest_stay"`,
  `implementation_version="1"`, inputs `{"calendar_entity_ids": [...], "keywords": [...],
  "guest_room_ids": [...]}` (its source's entities in canonical order, keywords after the
  `KeywordClassifier` normalization in canonical order, `GuestStayDefaults.guest_room_ids` in
  canonical order; an absent source contributes empty lists). `household.planned_absence` is
  `core_producer_id="layer2.household.planned_absence"`, `implementation_version="1"`, inputs
  `{"calendar_entity_ids": [...], "keywords": [...]}`. The one-hour and 14-day horizons and the
  union and coalescing rules are part of the version. Panel declarations are runtime data and never
  change a fingerprint.
- **Provenance (CA4-165).** Each fact carries `FactSource(kind="analyzer", source_id=<its
  core_producer_id>, source_type=None, actor_type="heima", configuration_fingerprint=<its execution
  fingerprint>)` and the producing cycle's `correlation_id`: it is derived by combining calendar
  windows and declarations, never a direct read. `actor_type` stays `heima`: who declared lives only
  in the declaration audit, never in the fact. `route_fingerprint` is SHA-256 over RFC-8785
  canonical JSON of the sorted list of the sources contributing to the active value
  (`"calendar:<entity_id>"`, `"declaration:<declaration_id>"`), and `None` when the fact is inactive
  or unavailable; a change of contributing sources at an unchanged value is therefore recorded.
- **Configuration.** At most one `DeclaredContextCalendarSource` per fact and one
  `GuestStayDefaults` are staged with the registry generation (§2.5) by an administrator. The calendar
  category names `guest_stay` and `planned_absence` are core-reserved; the keywords are
  administrator-defined, with suggested defaults per shipped locale (for example Italian "ospiti" and
  "vacanza, ferie, viaggio"). Each fact has its **own** classifier with exactly its one category,
  so one event such as "on holiday, grandparents at home" can activate both facts; a shared
  classifier with `priority_order` would drop one. The core stages one Layer-0
  `CalendarViewRequirement` per configured calendar entity (Layer 0 §4.1). Staging rejects an unknown
  `calendar.*` entity, an empty keyword list, an unknown `guest_room_ids` room, and a duplicate
  source per fact.
- **Panel declarations** are Layer-2 data outside the composed generation, saved at once with a
  revision check like recipient preferences (Layer 6 §5.4): they have no dependents and need no
  change set. A declaration always starts at its save instant; a future plan belongs in the
  calendar. It ends at its `end` or when a resident or administrator ends it; an ended or expired
  declaration is retained only in the declaration audit. A `guest_room_ids` room removed by a later
  generation is dropped from the declaration.

**Structured value contracts (CA4-155).** Each fact has the Layer-1 `FactValueContract` of kind
`structured` with a core-registered closed schema, below. A consumer binds a fact only by naming the
exact `schema_id` (a Layer-5 plan input, Layer 3's household-context censoring, a Layer-8 entity
mapping) and reads only the schema's fields; staging rejects a binding that names another schema
or expects a `boolean`, `categorical` or `numeric` contract. No `FusionRule` strategy accepts a
structured input and no Initial-V3 formula declares one, so these facts cannot be fused or relabeled;
Layer 7 slots cannot bind them (Layer 7 §5). A new or changed field is a new schema version, hence a
changed contract and a `breaking` impact (Layer 0 §4.7).

| Schema | Fields (all required) |
|---|---|
| `household.guest_stay.v1` | `active: bool`; `guest_room_ids: tuple[room_id, ...]` (registered rooms, canonical order) |
| `household.planned_absence.v1` | `active: bool`; `start: EvidenceInstant \| None`; `end: EvidenceInstant \| None`; `end_beyond_horizon: bool` |

**`household.guest_stay`** has the `household.guest_stay.v1` value `{"active": bool,
"guest_room_ids": [room_id, ...]}` (canonical order; empty when inactive).

- It reads only calendar windows active now; its requirement declares the core minimum horizon of
  one hour, required by Layer 0 to be positive, and reads no upcoming window.
- It is `active` when at least one source is active: a matching active calendar window (with
  `GuestStayDefaults.guest_room_ids`) or an active panel declaration (with its own rooms).
  `guest_room_ids` is the union over the active sources.
- If a configured calendar read fails and an active panel declaration exists, the fact is still
  `active` (the stay is known); with no active declaration it is `available=False`.

**`household.planned_absence`** has the `household.planned_absence.v1` value `{"active": bool,
"start": EvidenceInstant | None, "end": EvidenceInstant | None, "end_beyond_horizon": bool}`.

- It reads active and upcoming calendar windows over a core-fixed horizon of **14 days**, which is at
  least the ceiling of the comfort-trajectory minimum absence duration plus the largest admitted
  recovery duration (7 + 7 days, Layer 5 §7.1); it never needs to see a whole long absence.
- Matching intervals from every calendar source and every active panel declaration form one
  union: exact duplicates collapse, and overlapping or directly adjacent intervals coalesce to their
  earliest start and latest end. Source identity has no precedence. The fact is `active` only while
  a coalesced interval contains the cycle instant (never merely upcoming), and then carries that
  interval's `start` and `end`; when the coalesced end lies beyond the horizon, `end` is the horizon
  end and `end_beyond_horizon=true`, which only means "ends later". An inactive fact carries `None`
  bounds and `false`.
- A differently categorized window never cancels or overrides a matching absence window.
- If any configured calendar read fails, the fact is `available=False`: a missing source could move
  the end, so neither `active` nor the end is certain.

### 2.10 Security and opening state facts (CA4-126)

Heima observes, and never commands, alarm panels, locks and opening contacts. Three core fact types
with closed vocabularies make their state comparable across integrations; each is an ordinary
`Sensor` with a `StateReadBinding` and a `MappingInterpretation` whose mapping covers every state the
bound HA entity can report (staging rejects a partial mapping without `NO_DEFAULT`; an unmapped or
unavailable state yields `available=False`).

| Fact type | `where` | Values |
|---|---|---|
| `security.alarm_mode` | casa | `disarmed`, `armed_home`, `armed_away`, `armed_night`, `armed_vacation`, `arming`, `pending`, `triggered` |
| `security.lock` | the room owning the opening, with `related_opening_id` | `locked`, `unlocked`, `jammed` |
| `opening.open` | the room owning the opening, with `related_opening_id` | boolean (`True` = open) |

At most one `security.alarm_mode` Sensor exists, and at most one `security.lock` and one
`opening.open` Sensor per opening. `security.alarm_mode` and `security.lock` are read only by
Layer-5 policies (for example `safety.posture_check`, Layer 5 §7.5). `opening.open` is the one
opening-state fact: Layer-5 policies read it, and a Layer-3 `observed_opening_state` slot may bind it
as physical exchange evidence (Layer 3 §4.8.2), never as a security input. No Layer-4 security claim
is introduced, and Heima never derives a security conclusion of its own from these facts.

## 3. `Sensor`

```python
@dataclass(frozen=True)
class StateReadBinding:
    entity_id: str
    source: Literal["state"] = "state"

@dataclass(frozen=True)
class AttributeReadBinding:
    entity_id: str
    attribute: str
    source: Literal["attribute"] = "attribute"

@dataclass(frozen=True)
class CalendarWindowReadBinding:
    entity_id: str
    source: Literal["calendar_windows"] = "calendar_windows"

ReadBinding = StateReadBinding | AttributeReadBinding | CalendarWindowReadBinding
PhysicalEvidenceAdmission = Literal["immediate", "corroborating"]
PhysicalEvidenceVacancy = Literal["required", "sufficient"]  # CA4-204

@dataclass(frozen=True)
class UnitConversionRef:
    conversion_id: str
    version: str

@dataclass(frozen=True)
class QuantitativeUnitContract:
    source_unit: str
    canonical_unit: str
    source_unit_authority: Literal["ha_state_metadata", "declared_attribute_contract"]
    conversion_ref: UnitConversionRef | None  # None only for exact source==canonical identity

@dataclass(frozen=True)
class Sensor:
    sensor_id: str             # stable Heima logical-reading id, not an HA entity_id; non-empty and
                               # one dotted-name segment when used in a per-sensor fact namespace
    binding: ReadBinding
    where: Location            # Layer 1 §5
    fact_type: str             # Layer 1 §3 naming convention — e.g. "occupancy.evidence.motion.pir_a",
                                 # "room_signal.illuminance", "external.outdoor_temp"
    interpretation: Interpretation
    device_id: str | None = None   # HA device_registry id, reference only — never a live dependency,
                                     # same pattern as Zone↔Label (Layer 1 §6). Groups sibling
                                     # entities in the admin panel and powers "register one role,
                                     # suggest the others" discovery (e.g. a thermostat's Sensor role
                                     # suggests its hvac_unit Actuator role, same physical device).
    related_opening_id: str | None = None  # optional physical Topology reference for a reading made
                                            # at/through one opening (contact, cover position, local
                                            # illuminance, etc.). It is not a Location tier and never
                                            # an HA entity id; staging requires a room-scoped Sensor
                                            # whose room is the owning room of this Opening (§3,
                                            # `related_opening_id` paragraph).
    unit: str | None = None         # HA's unit_of_measurement expected at registration time. Together
                                     # with expected_device_class/state_class, this is a source-shape
                                     # expectation; quantitative use is governed by unit_contract (§3.3).
    unit_contract: QuantitativeUnitContract | None = None  # required for numeric/bucket interpretation
    max_source_age: Window | None = None  # optional HA report-age gate on state/attribute reads
    numeric_bounds: tuple[float, float] | None = None  # inclusive canonical-unit range, numeric only
    expected_device_class: str | None = None  # expected HA device_class for this read path when the
                                              # entity metadata actually describes that path (§3.3).
    expected_state_class: str | None = None
                                              # expected HA state_class for the read path; None is
                                              # deliberate when no state class is applicable (§3.3).
    reliability: float = 1.0        # confidence reported when available=True (§3.2) — a fixed,
                                     # declared property of this specific device, never recomputed
                                     # per cycle. Default 1.0: without a concrete evidentiary reason,
                                     # a raw reading is fully trusted (Layer 1 §4.2's "not a guess"
                                     # principle) — a value other than 1.0 requires one (e.g. a
                                     # WiFi-based presence sensor with a known false-negative rate).
                                     # Irrelevant when available=False: confidence is always None
                                     # there (§3.2) regardless of reliability, because confidence
                                     # describes trust in an observation, and there is none to trust.
    physical_evidence_admission: PhysicalEvidenceAdmission | None = None
                                     # Required only for occupancy.evidence.*.* paths
                                     # (room or casa). "immediate" is an explicit
                                     # assertion that this normalized semantic evidence may be a
                                     # primary positive input; "corroborating" may contribute only
                                     # through a configured quorum or confirmation path. There is no
                                     # implicit upgrade based on HA device class or reliability.
    physical_evidence_vacancy: PhysicalEvidenceVacancy | None = None
                                     # Only for occupancy.evidence.*.* paths (CA4-204); None
                                     # stages as "required". "sufficient" asserts that one
                                     # available False of this reading may establish an empty
                                     # Location on its own (§5.3 step 2); "required" needs every
                                     # evidence group to read False. Never implied.
    recovery_observation: Literal["none", "observed", "power_evidence"] = "none"
                                     # membership in Layer 0's RecoveryObservationSet (Layer 0 §7.1);
                                     # "power_evidence" requires a boolean state Sensor at casa
                                     # (True = mains power present) and is unique per generation
    correlation_group: str | None = None
                                     # Required with physical_evidence_admission. Same non-empty
                                     # stable id means readings share a physical/device/model
                                     # failure mode and cannot be counted independently by the
                                     # physical-evidence formula. It is never an HA entity id.
    display_name: str | None = None  # presentation name (§2.7); None: the HA entity's current name
```

Every Home Assistant **readable signal path** Heima cares about is registered exactly once, here —
one registry, not several independently-configured entity lists for different purposes (§1).
Staging rejects a second Sensor, administrator-authored or core-generated, on a readable signal
path that already has one; several consumers read the one fact instead. A
readable signal path is more precise than an entity id: one HA entity may legitimately produce
several `Sensor`s when different parts of it mean different facts (for example a `climate.*` entity's
state, `current_temperature`, and `hvac_action`; or a device whose sibling entities share the same
`device_id`). The uniqueness invariant stays `(fact_type, Location)` (§2.3), not "one `Sensor` per
entity id." What must never happen is two producers claiming the same `(fact_type, Location)`, or one
producer hiding several facts inside one bundled output.

**Per-sensor room-occupancy evidence has a reserved namespace.** A physical reading that contributes
to room occupancy produces exactly `occupancy.evidence.<kind>.<sensor_id>`, at that room's
`Location`, where `<kind>` names its normalized evidence semantics (for example `motion`, `presence`,
or `contact`) and `<sensor_id>` is this `Sensor`'s stable Heima id. The suffix is never a Home
Assistant `entity_id`: an HA rename, re-pair, or replacement can change the `binding` while preserving
the logical evidence identity and its history. Conversely, a semantically different evidence role
gets a new `sensor_id`, even if it happens to read the same HA device. This makes several PIR/mmWave
readings in one room separately addressable by `FactRef` while preserving the one-producer-per-
`(fact_type, Location)` invariant. The derived physical room fact is `occupancy.physical`; Layer 4
alone resolves the canonical semantic `occupancy`. `occupancy.physical` is the standardized
physical room-occupancy ground truth a core learner may bind; individual evidence facts are never
training labels. A core learner may equally bind Layer 4's resolved `occupancy` claim restricted
to labels of physical provenance (Layer 4 §9.1): with that filter its `present`/`absent` labels are
exactly the physical conclusion, and a runtime path that triggers on resolved occupancy keeps its
training and serving signal identical (Layer 3 §4.4.1). Only the evidence layer carries a per-sensor suffix.

**Casa occupancy evidence follows the same boundary.** Whether anyone is physically in the house is
occupancy at casa scope, the same fact family as a room (CA4-120). A physical reading registered
for the house rather than a Room produces `occupancy.evidence.<kind>.<sensor_id>` at
`Location(scope="casa")`. The one producer of `occupancy.physical` at casa is the core-generated rule
of §2.8.2 (CA4-194): it aggregates every Room's `occupancy.physical`, those casa evidence inputs and
the core person evidence. Casa occupancy evidence is physical only (motion, mmWave, contact, a person classification
from vision): a Sensor in this namespace may not bind an identity tracker (`device_tracker.*`,
`person.*`). The one exception is the core-derived person evidence of §2.8.1, always
`corroborating`. Layer 2 never claims the semantic `occupancy` fact itself.

**Cooking heat sources have a reserved per-source namespace (CA4-160).** A normalized reading that
a specifically identified cooking heat source is actively heating (a cooktop or burner aggregate,
an oven in active heating; never a generic smart plug) produces exactly
`appliance.cooking_heat_source_active.<id>` at its kitchen room, with a `boolean` value contract.
`<id>` is the producer's stable Heima id, a `sensor_id` or, for an aggregate such as several
burners, the `fusion_id`; never a Home Assistant `entity_id`. A semantically different source gets a
new id, even on the same device. Several sources therefore coexist in one room under the
one-producer-per-`(fact_type, Location)` invariant, each with its own provenance. The unsuffixed
`appliance.cooking_heat_source_active` is never a producible fact type; Layer 4's `cooking` profile
binds the per-source facts (Layer 4 §9.4).

Whether a resident is home is a different question, household presence, produced only from
residents' HA persons (§2.8.1) as `presence.household` at casa; Layer 4 resolves the semantic
`presence` claim from it. Occupancy says someone is inside; presence says the household is home.

**Physical-evidence quality is explicit and generic.** Every sensor in either reserved evidence
namespace declares both `physical_evidence_admission` and `correlation_group`; every other Sensor
must leave both unset. An integration that distinguishes a person from generic motion maps only its
declared `person` classification to a person-evidence fact (for example
`occupancy.evidence.vision_person.front_camera`). Generic motion, unknown-object, or object-class
observations are distinct normalized facts and cannot silently become person evidence. A camera/model
whose person classification can be confused with moving equipment is registered `corroborating`, not
`immediate`, unless an administrator deliberately accepts that risk for the specific logical reading.

`reliability` reports confidence in one observation; admission controls whether that observation may
be sufficient to establish a positive physical conclusion; vacancy controls whether its `False` may
be sufficient to establish an empty one (CA4-204); correlation controls whether two readings
may accumulate as independent evidence. These are deliberately separate axes. Two sibling entities
or pipelines from one camera, bridge, or physical detector use the same `correlation_group`, even when
their `sensor_id`s and fact types differ. A single independent sensor may use its own stable group id.

`workday_entity` becomes a `Sensor` too; its calendar-override behavior is a `PrecedenceStrategy`
`FusionRule` (§5), not a property of the sensor itself. `ExternalContext`'s slots become
`Sensor(binding=StateReadBinding(entity_id="<adapter_entity>"), fact_type="external.<slot>",
where=Location(scope="casa"))` — the adapters behind them (OWM, Protezione Civile) stay ordinary HA
integrations exposing ordinary entities, not a Layer 7 concern.

`related_opening_id` gives an observation the same optional physical precision that `Actuator.opening_id`
gives a command endpoint (§2.4), without changing `Location`: a window contact, shutter-position
sensor, or illuminance sensor can identify the opening it concerns, while an ordinary room temperature
or light sensor leaves it unset. If set, the referenced opening must exist, must not be a `passage`
(it has no state to observe; Layer 1 §7), and the Sensor's `where`
must be exactly its owner room (not `casa`, `zone`, or `rooms`). A derived fact may preserve that
identity only when staging can trace every contributing physical Sensor to the same
`related_opening_id`; otherwise it is not admissible as an opening- or cover-specific binding. This
prevents a multi-window room from being silently treated as one physical aperture.

**Source-shape expectation.** `unit`, `expected_device_class`, and `expected_state_class` are the
frozen metadata expectation of the specific HA read path. They make staging validation and later
configuration-drift diagnostics possible; they do not turn Home Assistant metadata into a Heima fact
semantic or select an `Interpretation`. Quantitative unit validation/conversion
is the separate explicit `QuantitativeUnitContract` below. A path whose enclosing entity
does not describe the value it exposes (for example `weather.*` or an attribute of `climate.*`) leaves
the inapplicable expectation unset. The explicit binding and `Interpretation` remain authoritative.

### 3.1 `ReadBinding` — how HA data enters a `Sensor`

`ReadBinding` is the adapter between Home Assistant's entity model and Heima's cleaner `HouseFact`
model. It answers one question only: **which raw input is handed to `Interpretation` this cycle?**
It does not interpret, bucket, fuse, classify, or decide confidence. Those stay `Interpretation`,
`FusionRule`, and `Provenance` concerns respectively.

Three binding shapes are enough for the concrete HA surfaces Heima already uses:

- **`StateReadBinding`** reads the entity's primary `state` string. This covers binary sensors,
  switches, media players, device trackers, lock/alarm-style vocabularies, and helper entities.
- **`AttributeReadBinding`** reads one named HA state attribute. This covers multi-signal entities
  such as `climate.*` (`current_temperature`, `temperature`, `hvac_action`) without pretending the
  entire entity is one fact or forcing bespoke code outside this registry.
- **`CalendarWindowReadBinding`** reads only the raw windows active **now** for one `calendar.*`
  entity through Layer 0's `active_now` view (§3.4.1 of the Layer 0 spec); staging registers that
  entity in Layer 0's calendar cache with a zero upcoming horizon (same section). It passes raw event
  summary/start/end data to `CalendarInterpretation` (§4); category classification still happens here
  in Layer 2, never in Layer 0. A predictive Layer-5 consumer does not route future events through a
  `Sensor`: its plan stages a finite `CalendarViewRequirement` and reads the matching
  `FrozenCalendarView` from its `DecisionSnapshot` (Layer 0 §4.1, Layer 4 §5.1), retaining each
  event's start/end/summary for a decision such as notifying today about tomorrow's event. It never
  calls Layer 0's live `upcoming_starts_within` method during policy evaluation; Layer 4 only
  transports the frozen view.

The binding output is a small raw value or small sequence of raw values already available in Home
Assistant's in-memory state/context for the current cycle. It is never a network fetch, disk read, or
fresh service call. If a binding would require an external fetch to answer, that fetch belongs in the
upstream HA integration/adapter that exposes an entity, not in Layer 2's hot path.

Binding failure maps to `available=False` before `Interpretation` runs (§3.2): missing entity,
`unknown`/`unavailable` state for `StateReadBinding`, missing attribute for `AttributeReadBinding`,
or a calendar binding that cannot obtain raw event windows from Layer 0's pre-DAG calendar
extraction. An empty-but-successful calendar result is not a binding failure; it is handed to
`CalendarInterpretation`, which may then produce no category and therefore `available=False` by its
own rule (§3.2/§4).

`Sensor.device_id` stays a grouping/reference field, not the thing being read. If HA reports a
`device_id` for the bound entity, multiple `Sensor`s may share it so the admin panel can present one
physical device with several facts and actuator roles. The same physical device may also have one or
more `Actuator` records (§6); this is expected, not a modeling conflict.

### 3.2 `available` when the producer cannot form a usable fact assertion

A `Sensor` is what actually sets `Provenance.available` (Layer 1 §4.1) — this is where a usable fact
assertion is first decided, by a concrete rule, not by each producer's discretion:

- **The binding cannot produce raw input**: the entity does not exist; a state binding reads
  `unavailable` or `unknown`; an attribute binding targets a missing attribute or an entity whose
  state is unavailable; or a calendar-window binding cannot obtain raw event windows from Layer 0's
  pre-DAG calendar extraction. `available=False`, `confidence=None` (Layer 1 §4.1). The
  `Interpretation` (§4) is not run at all in this case; there is no raw input to interpret. (`value`
  carries no defined content here — Layer 1 §3 — a producer may leave it at `None`, but nothing
  downstream may rely on that.)
- **The binding succeeds, but its `Interpretation` cannot produce an interpretable value from what
  it read**: `available=False`, `confidence=None`, same as above. Whether this case can happen at all
  is **not** a fixed fact about which `Interpretation` type is in use — it is a declared property of
  the specific registration, resolved 2026-09-05 alongside collapsing three hardcoded-vocabulary
  variants into `MappingInterpretation` (§4):
  - `NumericInterpretation` and `BucketInterpretation` are total over a valid finite numeric input:
    the former returns the normalized number and the latter's ordered chain of `upper_bound`s plus its
    open-ended top bucket covers the entire real line. A raw input that fails §4's strict numeric
    parser is instead an interpretation type failure: `available=False`/`confidence=None` with a
    diagnostic, never a coerced number or a guessed bucket.
  - `MappingInterpretation` is total, or not, depending on its own `default` field (§4):
    `default=<value>` means a raw state absent from `mapping` still produces a defined value — no
    "can't interpret" case for that registration; that value is a boolean or a string of the
    mapping's own contract (§2.3). `default=NO_DEFAULT` means a raw state absent from `mapping` is deliberately
    treated the same way `CalendarInterpretation`'s open vocabulary is
    (below) — an explicit, reviewable choice a `Sensor` producer makes ("I only know how to speak for
    these specific states, nothing else"), not an assumption baked into a dataclass type the way the
    three collapsed variants used to make it.
  - `CalendarInterpretation`'s `KeywordClassifier` vocabulary is admin-defined and inherently open —
    a real event can legitimately match no configured category. "No current event to classify" is the same
    case as a `MappingInterpretation(default=NO_DEFAULT)` producer running out of vocabulary, just reached
    by a different mechanism (fuzzy keyword scan vs. exact lookup, §4). Either way, this is *not* a
    value in the interpretation's own output space (there is no implicit "none" category) — it is the
    absence of a signal from this `Sensor`, which is exactly what `available=False` exists to mean,
    not a value to invent. (This is what makes `PrecedenceStrategy`'s `workday_entity` fallback,
    §5.1, actually work: it falls through to the raw entity specifically because the calendar
    `Sensor` reports `available=False` here, never because it reports some "none" value
    `PrecedenceStrategy` would have to special-case.)
- **A declared source freshness or numeric range gate fails**: for a state/attribute binding with
  `max_source_age`, the HA state's `last_reported` must be timezone-aware, no later than the current
  cycle instant, and no older than that positive `Window`. HA `last_updated` means that state or
  attributes changed, so it cannot reject an identical value that HA reported again. This gate
  proves an HA entity report, not necessarily a new physical device measurement: an integration
  that does not publish identical device readings cannot use it to prove those readings occurred.
  Setting `max_source_age` is the registration's explicit assertion that the HA entity reports
  within that maximum silent interval while healthy; an event-driven binding that only
  publishes changes leaves it `None` unless its integration separately guarantees reports.
  This is validated for shape at staging, but the physical reporting promise cannot be
  inferred or proved merely from an HA timestamp.
  A staged binding with this gate arms one ordinary Layer-0 `AtJob` with
  `basis="wall_clock"` (the strict form of Layer 0 §3.1's deadline-construction rule) for the first representable instant strictly after
  `last_reported + max_source_age`.
  A newer report re-arms the same job id; cancellation/replacement uses the
  shared scheduler, never a Sensor-specific timer loop. At due, a fresh
  frozen HA intake rechecks `last_reported` before declaring unavailable;
  it neither invents a report nor writes a same-value fact. Startup does not
  replay missed expiry callbacks: its first fresh intake checks the current
  age and Layer-0 process coverage already marks the interrupted interval.
  For a numeric binding with
  `numeric_bounds`, the converted canonical-unit number must be finite and within its inclusive
  ordered bounds. Otherwise the fact is `available=False`, `confidence=None` with a diagnostic;
  no previous valid value is substituted. If a report-age limit expires between cycles, the
  expiry instant is passed as a required-stream observation-gap start to Layer 0 §4.4;
  the unavailable `HouseFact` itself is emitted at the detecting cycle's instant and is
  never backdated. Staging rejects either field on an inapplicable binding,
  a nonpositive `max_source_age`, bounds other than two finite non-boolean
  numbers with lower <= upper, or a missing unit contract. Both gates enter
  the Sensor's execution fingerprint.
- **Otherwise**: the `Interpretation` produces `available=True` with a real `value` and
  `confidence=Sensor.reliability` — resolved 2026-09-05, replacing an earlier, hardcoded
  `confidence=1.0`. `reliability` defaults to `1.0`, so this is unchanged for the common case; it is
  not computed dynamically from this cycle's data, it is the fixed, declared value from the
  `Sensor`'s own registration (Layer 1 §4.2 — "a raw reading is either fully trusted or absent, no
  in-between without a concrete evidentiary reason," now an actual mechanism instead of an
  unexercised allowance).

### 3.3 Source-shape drift diagnostic — mechanism

**Resolved 2026-09-05.** Checked at the same point an `Interpretation` already reads the entity's raw
input (§3.1/§4) — the bound entity's live `unit_of_measurement`, `device_class`, and `state_class`
are already available there for state/attribute bindings, so this costs nothing beyond binding
extraction and §2.2's no-blocking-I/O contract holds unchanged. If a live, applicable metadata value
differs from its registered expectation, a diagnostic event is raised (Layer 0 §10, producer diagnostics, the same
mechanism Layer 1 §4.3 uses for an `evidence` shape violation). Device/state-class drift and
unit metadata that does not describe the bound read path remain diagnostic-only;
there is no automated correction. Quantitative unit drift is different because
it changes the meaning of a number, so the following gate also makes that
reading unavailable before `NumericInterpretation` or `BucketInterpretation`
can emit a value.

Every quantitative `Sensor` using `NumericInterpretation` or
`BucketInterpretation` has one immutable `QuantitativeUnitContract`. It names
the exact source unit, canonical Heima unit and, when these differ, one
core-registered `UnitConversionRef` whose frozen pure converter declares that
exact input/output unit pair. An exact same-unit binding uses identity with
`conversion_ref=None`. There is no implicit scaling, offset or UI-dependent
unit selection. The converted finite number is the only value passed to
numeric output or bucket thresholds, and downstream typed bindings validate
the declared canonical unit. The core unit-conversion registry is
bootstrap-frozen, versioned and pure; a changed conversion semantic version
invalidates dependent staged generations/artifacts under the composed-generation
impact rule (Layer 0 §4.7). It never receives a raw HA object or executes on a learning or
action path.

Staging rejects a quantitative Sensor with no unit contract, empty/unknown
core unit tokens, a missing or wrong conversion for a differing unit pair,
or a mismatch between its declared canonical unit and any staged typed
consumer of that fact. The canonical unit enters the Sensor's definition
fingerprint; a change invalidates dependent consumers. With
`source_unit_authority="ha_state_metadata"`, the bound state
must expose applicable HA `unit_of_measurement` equal to `source_unit` at
staging and at every valid read; `Sensor.unit` must equal it. Missing or
changed live unit makes the reading `available=False`, `confidence=None`
and raises the drift diagnostic. With
`source_unit_authority="declared_attribute_contract"`, only an explicit
`AttributeReadBinding` may use the developer-declared attribute source unit;
the enclosing entity's unrelated unit metadata is never treated as that
attribute's unit. Staging fingerprints the attribute path and declared unit;
changing either requires a new generation. Runtime still rejects invalid,
non-finite raw or converted numbers. No automatic conversion is selected
solely because a new HA unit string happens to match another registered
converter; that change needs staging under a new source-unit contract.

### 3.4 HA-assisted environmental discovery — staging only

Home Assistant metadata can make registration faster, but cannot establish house semantics. During
configuration staging, the adapter may inspect the already-present HA state object and emit an
ephemeral `EnvironmentalDiscoveryCandidate`:

```python
@dataclass(frozen=True)
class EnvironmentalDiscoveryCandidate:
    entity_id: str
    read_path: ReadBinding
    domain: str
    device_class: str | None
    state_class: str | None
    unit: str | None
    device_id: str | None
    suggested_location: Location | None
    suggested_slot: str | None
    confidence: Literal["auto_compatible", "review_required"]
    required_admin_decisions: tuple[str, ...]
```

The candidate is an admin-facing staging aid, not a `Sensor`, a persisted raw HA payload, or a
runtime data path. Accepting it creates an ordinary explicit `Sensor` with a concrete binding,
`fact_type`, `Interpretation`, source-shape expectation, and any required topology relationship;
declining it leaves the generation unchanged. Discovery performs no network call, service call, or
continuous scan in Layer 2's cycle path.

`auto_compatible` means only that HA exposes a physically shaped reading whose device class, state
class, and unit are compatible with an unambiguous *candidate slot*: temperature, relative or absolute
humidity, pressure, carbon dioxide, illuminance, irradiance, PM2.5, wind, or precipitation. It may
prefill the binding and source-shape expectation, but the admin still assigns the indoor/outdoor and
room/exterior meaning and accepts the registration. `review_required` covers readings for which HA's
metadata does not determine Heima semantics: window/contact and cover state, weather and climate
attributes, AQI, and existing HA binary/threshold helpers. Apart from occupancy evidence, these
yield no entity suggestion: they are offered only as sources of a consumer's requirement (below,
"Requirement sources", and Layer 8 §6.6 "Producer fields", CA4-209). A weather entity is read per
attribute through `AttributeReadBinding`, never as one opaque "weather sensor". For a helper,
Heima preserves HA's established threshold logic and uses its output only where a requirement asks
for a boolean; it does not recreate the threshold from raw measurements.

**Occupancy evidence candidates (CA4-196).** A `binary_sensor` whose device class is `motion`,
`occupancy` or `presence` yields one `review_required` candidate with `suggested_slot`
`occupancy_evidence`. It prefills a room-scoped evidence Sensor (§3): `suggested_location` is the Room
linked to the entity's HA area, or else to its device's area; `<kind>` is `motion` for `motion` and
`presence` for `occupancy` and `presence`; `sensor_id` is `<room_id>_<kind>`, with the suffix `_2`,
`_3`, ... when that id is taken; `fact_type` is `occupancy.evidence.<kind>.<sensor_id>`; the
interpretation maps `on` to `True` and `off` to `False`; `correlation_group` is
`device:<device_id>` when the entity has a device, else `sensor:<sensor_id>`. Its
`required_admin_decisions` are the Room and the `<kind>`; `physical_evidence_admission` is prefilled
`immediate` for both kinds and stays editable (CA4-239, which replaces "never prefilled"). The candidate leaves `physical_evidence_vacancy` unset (`required`);
`sufficient` is never prefilled (CA4-204). An entity that is already a Sensor's readable signal path yields no
candidate. Only an entity that HA's registry marks enabled, not hidden and without an entity category
yields a candidate (Layer 8 §6.5, CA4-218). Each candidate slot and the occupancy evidence candidate are also purpose templates of
the Sensor form (Layer 8 §6.6, CA4-198): the same prefill, starting from a template instead of an
entity.

**Environmental slot prefill (CA4-208).** An `auto_compatible` candidate prefills the binding, the
source-shape expectation (`unit`, `expected_device_class`, `expected_state_class`), the
`numeric_interpretation` and the `unit_contract` from HA's metadata. Its location stays a
`required_admin_decisions` item: a Room, or `casa` for an outdoor reading. Once the location is
chosen, the prefill derives the ids, by the Layer 1 §3 registry-id suffix rule that occupancy
evidence uses:

- at a Room: `sensor_id` `<room_id>_<slot>`, `fact_type` `room_signal.<slot>.<sensor_id>`;
- at `casa`: `sensor_id` `outdoor_<slot>`, `fact_type` `external.<slot>.<sensor_id>`;
- with the suffix `_2`, `_3`, ... on `sensor_id` when that id is taken.

`<slot>` is the candidate slot's canonical token (`temperature`, `relative_humidity`,
`absolute_humidity`, `pressure`, `carbon_dioxide`, `illuminance`, `irradiance`, `pm25`, `wind`,
`precipitation`). Both ids remain editable before apply; they are prefill, not a rule on
administrator-authored Sensors.

**Suggested Room (CA4-221).** As for occupancy evidence, an environmental candidate's
`suggested_location` is the Room linked to the entity's HA area, or else to its device's area. The
prefill sets the location to it and derives the ids from it; the location stays a
`required_admin_decisions` item, confirmed by accepting the prefill (Layer 8 §6.5, CA4-241) or
changed. With no linked Room the
location stays unset. `casa` is never suggested: an HA area does not tell an outdoor reading
(above, "Discovery must never infer indoor versus outdoor placement"). A producer Sensor created
for a consumer takes the consumer subject's Location instead, when the requirement admits it
(Layer 8 §6.6, CA4-209).

**Requirement sources (CA4-209).** A consumer's `ProducerRequirement` (Layer 8 §6.6) lists the HA
entities that can produce it, and prefills the `Sensor` created from one:

- **Numeric state.** A `sensor` entity whose device class, state class and unit match the
  requirement's slot by the candidate-slot rule above, with the same prefill (binding, source-shape
  expectation, `numeric_interpretation`, `unit_contract`; ids by the slot prefill rule when the
  requirement fixes no `fact_type`).
- **Boolean state.** An entity whose state is `on`/`off`: a `binary_sensor` (restricted to the
  requirement's `device_classes` when it names some), an `input_boolean` or a `schedule`. The
  prefill is a `StateReadBinding` with a `MappingInterpretation` mapping `on` to `True` and `off` to
  `False`; any other state yields `available=False`.
- **Categorical state.** An entity of a domain whose state vocabulary is closed in HA and mapped by
  the core onto the requirement's vocabulary: `alarm_control_panel` for `security.alarm_mode`,
  `lock` for `security.lock` (§2.10), and the HVAC mode of a `climate` entity for
  `observed_hvac_mode`. The prefill is the complete mapping (§2.10).
- **Hazard states (CA4-246).** The casa `environment.wind_hazard` and
  `environment.precipitation_hazard` facts (Layer 5 §3.2) are produced by a boolean `Sensor` (the
  boolean state rule above, for example a rain `binary_sensor`) or by a
  `numeric.hysteresis_condition.v1` FusionRule with `direction="above"` whose input is a casa
  quantitative Sensor of the matching candidate slot with `expected_state_class="measurement"`
  or, for wind, the `weather` `wind_speed` attribute row. Registration rejects a non-boolean
  output contract, a non-casa Location, another producer kind or strategy, and a competing
  producer for that `(fact_type, Location)`; the Fusion thresholds own the hysteresis.
- **Privacy state (CA4-247).** The `privacy.active` fact of a Room (the input of the Layer 5 §3
  `privacy` optional direct axis) is declared, never inferred: it is produced only by a boolean
  `Sensor` (the boolean state rule above, for example an `input_boolean` or a `schedule`) located
  at that Room. Room occupancy is not privacy, so no occupancy claim or Fusion produces it.
  Registration rejects a non-boolean output contract, a casa or Zone Location, another producer
  kind, and a competing producer for that `(fact_type, Location)`.
- **Attribute rows.** A closed core table, versioned like the channel catalog (§6.1), names each HA
  state attribute that can produce a requirement, after HA's entity contracts: the attribute, the
  slot (a candidate-slot token above, or a Layer 3 slot where no token exists), and where the unit
  comes from. A row prefills an `AttributeReadBinding`, the unit contract, and the ids by the slot
  prefill rule once the location is chosen. Each row is the purpose template
  `layer2.attribute.<domain>.<attribute>` with the row's slot (Layer 8 §6.6, CA4-248); like the
  other weather and climate attributes it yields no entity suggestion. The Initial-V3 rows are:

  | Domain | Attribute | Slot | Unit |
  |---|---|---|---|
  | `weather` | `temperature` | `temperature` | attribute `temperature_unit` |
  | `weather` | `humidity` | `relative_humidity` | `%` |
  | `weather` | `pressure` | `pressure` | attribute `pressure_unit` |
  | `weather` | `wind_speed` | `wind` | attribute `wind_speed_unit` |
  | `climate` | `current_temperature` | `temperature` | attribute `temperature_unit` |
  | `climate` | `current_humidity` | `relative_humidity` | `%` |
  | `climate` | `hvac_action` | `actual_hvac_action` | categorical, HA's eight `hvac_action` values |
  | `climate` | `temperature` | `observed_hvac_target` | attribute `temperature_unit` |
  | `cover` | `current_position` | `observed_cover_position` | `%`, 0 closed to 100 open |

  A missing attribute yields `available=False` (§3.1). A weather entity has no current
  precipitation attribute (HA exposes precipitation only in forecasts), so it has no
  `precipitation` row. Attributes without a consumer (gust, bearing, dew point, apparent
  temperature, cloud coverage, UV index, visibility, ozone) have no row; a row is added, in a core
  revision, with the first consumer that needs it.

Every location, opening relation and threshold stays an administrator decision, as for discovery
candidates. AQI has no source rule until a requirement states its scale (see the AQI rule below).

Discovery must never infer indoor versus outdoor placement, an opening relationship, comfort or
safety thresholds, security/privacy meaning, occupancy meaning, an acceptable outdoor-air condition,
or an automation policy. An occupancy evidence candidate only prefills: its Room, `<kind>` and
admission remain administrator decisions. In particular an AQI/device-class label is not equivalent to the normalized
`outdoor_air_quality` guard required by Layer 3: the explicit Sensor/Interpretation or a dedicated
Layer 2 normalizer must state its scale and acceptable condition. Area and device-registry information
may suggest a location, but remain `required_admin_decisions`; only the accepted generation records
the resulting meaning.

This deliberately follows HA's entity metadata model rather than recreating a parallel taxonomy:
`device_class`, unit, and `state_class` identify the physical shape and statistics of a sensor value,
while weather integrations expose several values as entity attributes. See Home Assistant's
[sensor entity contract](https://developers.home-assistant.io/docs/core/entity/sensor/) and
[weather entity contract](https://developers.home-assistant.io/docs/core/entity/weather/). Those
contracts justify a candidate and validation aid, not an inference of a home's physical or policy
semantics.

### 3.5 Desktop-workstation normalization and privacy

A desktop client is an ordinary `Sensor` source, never a parallel computer-telemetry subsystem. The
official macOS Companion App can expose active use, frontmost application, microphone/camera use, and
device location capability; third-party desktop agents may expose comparable platform-specific paths.
Layer 2 accepts only explicit, per-Sensor opt-in registrations and normalizes them into bounded facts
such as `computer.interaction_active`, `computer.work_application_active`,
`computer.communication_application_active`, `computer.audio_video_input_active`, and
`computer.session_locked`. A static workstation's `where` is an administrator-declared room; a mobile
laptop's geographic/device location does not imply a room location without a separately declared local
binding.

No raw window title, document name, URL, meeting subject, participant, audio/video content, screen
image, keystroke, or unclassified application name becomes a `HouseFact`, formula input, learning
feature, or persisted Heima payload. Where an integration exposes the foreground application, its
binding maps it locally through an explicit reviewed category to one boolean normalized fact; the raw
value remains only in Home Assistant's source state. `computer.communication_application_active` plus
microphone/camera use may support a later deterministic `communication_session_active` fusion, but is
not itself proof of a call and never proof of work. A computer being active, unlocked, or in one room
does not itself prove that a resident is working.

This is deliberately capability- and privacy-based rather than integration-name-based: the source may
be replaced without changing a logical Sensor id or its normalized fact semantics. The administrator
must opt in separately to interaction, application-category, microphone/camera, and location paths;
there is no desktop telemetry default. These normalized facts can be current Layer-2 inputs to a
working-context contract, while a direct Layer-5 interruption policy may independently consume a
declared communication-session fact without waiting for learning.

### 3.6 Core solar-geometry bindings

Initial V3 obtains solar position through the existing Layer-2 `Sensor`
mechanism. When a staged environmental formula or learning definition needs
solar geometry, the core contributes exactly two reserved, casa-scoped Sensor
registrations: `solar_elevation` claims `external.solar_elevation` and
`solar_azimuth` claims `external.solar_azimuth`. Their respective
`AttributeReadBinding`s read `sun.sun` attributes `elevation` and `azimuth`
from the **same frozen HA state snapshot**. The Home Assistant Sun integration
publishes those attributes in degrees with azimuth clockwise from north
([Sun integration](https://www.home-assistant.io/integrations/sun/)); it is
the input source, not a second Heima solar-position calculation.

Both registrations use `NumericInterpretation`,
`QuantitativeUnitContract(source_unit="deg", canonical_unit="rad",
source_unit_authority="declared_attribute_contract",
conversion_ref=UnitConversionRef("angle.degrees_to_radians.v1", "1"))`,
`reliability=1.0`, and `max_source_age=Window(seconds=1800)`.
The frozen core converter is the pure finite `degrees * π / 180` operation;
its id/version and exact unit pair are registered under §3.3. The converted
elevation is bounded inclusively by `[-π/2, π/2]`, the clockwise-from-north
azimuth by `[0, 2π]`; `2π` is the same north bearing as zero for the
downstream cosine. These are `numeric_bounds` on the two Sensor registrations.
The 30-minute source-age limit permits the Sun integration's documented
day/night update cadence while preventing an old HA value from masquerading
as current geometry ([core Sun entity implementation](https://github.com/home-assistant/core/blob/dev/homeassistant/components/sun/entity.py)).

The two core-generated Sensors contribute the exact exclusive state
`FactTypeClaim`s through Layer 0's normal claim collision check. No administrator Sensor,
extension or formula may publish either claim concurrently, and another Sensor
cannot register either reserved `sun.sun` attribute path under a second fact
type because one HA readable signal path has one registered owner. Both facts carry
ordinary Layer-2 `FactSource` identity and the canonical radian unit; neither
contains raw HA attributes. A missing, unavailable, stale, nonnumeric or
out-of-range source makes the affected fact `available=False`; the
solar-incidence formula needs both available facts and therefore abstains if
either fails. Startup never reuses a pre-restart solar reading. The staged
source entity/attribute paths, converter version, bounds, age limit and HA
observer-location fingerprint enter the two Sensor execution fingerprints.
A changed HA home location is a staged source-definition update, as are a
source binding or converter version change. Until that new generation is
committed, solar geometry is unavailable; the composed-generation impact rule
(Layer 0 §4.7) then invalidates dependent solar
formula plans and learning artifacts; evaluation never queries HA location
or calculates an ephemeris on the policy path. Installations without a
usable Sun source may keep unrelated automations active, while a solar
dependent plan remains unavailable until fresh geometry arrives.

---

## 4. `Interpretation` — how raw binding input becomes a `HouseFact` value

```python
@dataclass(frozen=True)
class NoDefault:
    pass

NO_DEFAULT = NoDefault()
MappingDefault = bool | str | NoDefault

@dataclass(frozen=True)
class MappingInterpretation:
    mapping: dict[str, bool | str]      # raw string input -> normalized HouseFact.value, exact match.
                                          # All values plus default are booleans or all are strings
                                          # (§2.3, CA4-154): the output set fixes the Sensor's
                                          # boolean or categorical FactValueContract.
    default: MappingDefault = NO_DEFAULT
    # default=<value>: a raw string absent from `mapping` produces this value instead — always
    #   available=True once the binding succeeds (§3.2). This is how a boolean-style sensor
    #   ({"on": True, "charging": True, "full": True}, default=False), a presence sensor
    #   ({"home": True}, default=False), or a media-activity sensor ({"playing": "playing",
    #   "paused": "paused", "buffering": "buffering"}, default="idle") are expressed — the same
    #   exact-match-lookup mechanism, a configurable vocabulary instead of a hardcoded one per HA
    #   domain (resolved 2026-09-05, see below).
    #   default=None is rejected at staging (CA4-154): "no value" is NO_DEFAULT.
    # default=NO_DEFAULT: a raw string absent from `mapping` means "no interpretable value" —
    #   available=False (§3.2), the same mechanism CalendarInterpretation's own "no match" uses,
    #   generalized to any discrete vocabulary, not just calendar keywords.

@dataclass(frozen=True)
class NumericInterpretation:
    pass
    # A valid finite numeric input is first converted through the Sensor's staged
    # QuantitativeUnitContract, then becomes its canonical-unit float value.
    # There is no implicit range policy, rounding, or fallback here.

@dataclass(frozen=True)
class Bucket:
    label: str
    upper_bound: float | None   # None = open-ended top bucket

@dataclass(frozen=True)
class BucketInterpretation:
    buckets: tuple[Bucket, ...]         # ordered lowest to highest, e.g. dark/dim/ok/bright — at
                                          # least one entry; the ordered chain of upper_bounds plus
                                          # the open-ended top bucket makes this total over the
                                          # entire real line by construction, given a non-empty tuple;
                                          # thresholds use the Sensor contract's canonical unit

@dataclass(frozen=True)
class KeywordClassifier:
    keywords: dict[str, list[str]]      # category -> matching keywords
    priority_order: list[str]           # tie-break order when multiple categories match
    # Pure classifier: it accepts a finite sequence of strings and returns one configured category or
    # None. It owns normalization, matching, and deterministic priority; it performs no I/O and has
    # no calendar-time semantics.

@dataclass(frozen=True)
class CalendarInterpretation:
    classifier: KeywordClassifier
    # Calendar-specific wrapper: aggregates the summaries of active_now windows, then delegates their
    # classification to classifier. It works with any calendar.* backing; source choice is not model.

Interpretation = (
    MappingInterpretation | NumericInterpretation | BucketInterpretation | CalendarInterpretation
)
```

**Binding-input contract is exact and checked before cycles.** `StateReadBinding` supplies its valid
raw HA state string; `AttributeReadBinding` supplies its valid raw attribute value; either may feed
only `MappingInterpretation`, `NumericInterpretation`, or `BucketInterpretation`. Mapping is an exact
string lookup: an attribute value must therefore already be a `str`, with no `str(...)` conversion.
Numeric and bucket interpretations share one strict numeric parser: accept a non-boolean `int` or
finite `float`, or an ASCII decimal string whose entire content matches the regex
`[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?`; normalize it to a finite `float`.
Whitespace, locale formatting, booleans, `NaN`, infinity, malformed strings, and every other value are
type failures, producing `available=False`/`confidence=None` and a diagnostic. They never throw into
the cycle, silently coerce, convert units, or select a bucket. `CalendarWindowReadBinding` supplies
only `active_now` windows and pairs exclusively with `CalendarInterpretation`; the reverse pairing is
also exclusive. All of these compatibility and configuration checks occur during candidate-generation
staging, never as a runtime guess.

**Keyword classification is defined once; calendar use is only one wrapper.** `KeywordClassifier`
applies Unicode NFKC normalization, `casefold()`, and whitespace collapsing to temporary copies of
each supplied text and configured keyword. A keyword matches when its normalized text is a substring
of the normalized input. It gathers every matching category across the supplied texts, then returns the
category occurring earliest in `priority_order`, or `None`. Registration rejects an empty `keywords` mapping (CA4-157: a classifier must have at least one
category, so its `categorical` contract has a non-empty vocabulary), a `priority_order`
that does not list every key in `keywords` exactly once and no other category, any category with an
empty keyword list, or any individual keyword whose normalized text is empty. This includes an empty
or whitespace-only keyword beside valid keywords; no empty substring reaches matching.
`CalendarInterpretation` passes only the raw summaries of its active
windows to that classifier; stored `CalendarWindow.summary` remains unmodified. Thus overlap within one
calendar is deterministic without Layer 0 assigning a category. `None` means this Sensor has no signal
(`available=False`). Conflicts between separate `calendar.*` entities remain explicit consumer policy.

This closed union has four genuinely distinct decoding **mechanisms**: exact finite-vocabulary lookup
(`MappingInterpretation`), strict continuous numeric normalization (`NumericInterpretation`), numeric
range membership (`BucketInterpretation`), and calendar-window aggregation plus keyword classification
(`CalendarInterpretation`). **Resolved 2026-09-05** (`v3_backlog.md`): this union previously carried five members
(`BooleanInterpretation`, `MediaActivityInterpretation`, `PresenceInterpretation` alongside these
three); three of those were the exact same exact-match-lookup mechanism, each hardcoding its own
vocabulary instead of taking one as configuration. Collapsed into `MappingInterpretation`'s
`mapping`/`default`, with `NO_DEFAULT` as the explicit "no fallback value" sentinel, which also
extends for free to any future closed-discrete-vocabulary HA domain
(a lock, an alarm panel, a vacuum, `climate.hvac_action`...) without ever reopening this union for
that pattern again. A future variant is added the same deliberate way `FusionStrategy` gained
`FormulaStrategy` (§5.1) — only when a genuinely distinct decoding **mechanism** is found, never for
one sensor's convenience, which is exactly the discipline this collapse restores after
`MediaActivityInterpretation` had quietly drifted from it.

**`NO_DEFAULT` means "no fallback" — resolved 2026-09-08, narrowed by CA4-154.** "No interpretable
value" is always `default=NO_DEFAULT`, which yields `available=False`. A mapping's values and default
are restricted to booleans or to strings (§2.3), so `default=None` is no longer a legal output: the
2026-09-08 allowance for a real `None` value contradicted the typed `FactValueContract` (CA4-153). The
in-memory sentinel is the frozen dataclass singleton `NoDefault()`/`NO_DEFAULT` above; in
configuration/storage, the preferred representation is that the `default` field is absent, and a
JSON `null` is rejected. This keeps total and partial mappings mechanically distinguishable in tests
and in admin-authored config.

**Room occupancy, casa occupancy and household presence — independently tuned, never a shared timing policy.**
Layer 2 consumes the per-sensor evidence namespace above and produces `occupancy.physical` through
one core-generated `FusionRule` per room (§2.6.1) and one at casa (§2.8.2); Layer 4 resolves the canonical semantic `occupancy` from
that conclusion (and, for a room, an optional authorized indirect hint). Layer 2 separately produces
`presence.household` from residents' persons (§2.8.1); Layer 4 resolves the semantic `presence`
claim. Each carries its own strategy and `stability` (§5.2) — physical room occupancy keeps a
fast-on/slow-off default (`Stability(to_true=None, to_false=Window(seconds=120))`), while casa
occupancy and household presence can use more conservative pairs. They run independently per cycle;
sharing evidence vocabulary never shares a blocking path or timing policy.

---

## 5. `FusionRule` — how N facts become one derived `HouseFact`

**Genuinely separate from `Sensor`, not folded into it** — not every `Sensor` needs fusing (a
context-recording sensor can stand alone with no `FusionRule` referencing it), and not every fusion
has the same shape.

```python
@dataclass(frozen=True)
class FactRef:
    fact_type: str   # Layer 1 §3 naming convention
    where: Location  # Layer 1 §5
    previous_cycle: bool = False
    # Identifies "the HouseFact for this fact_type at this Location" — the same address every other
    # consumer in this architecture already queries by (Layer 0: "every HouseFact true in Location X"
    # is the generic query shape). A FusionRule's inputs are addressed this way, not by producer id,
    # specifically so it never needs to know or care whether a given input came from a Sensor or from
    # another FusionRule — see §5.6.
    #
    # This type addresses state facts only; a FactTypeClaim with emission_kind="event" is rejected at
    # registration because an event has no current value to address.
    #
    # `previous_cycle` defaults to False: current-cycle value in §5.6's topological order. True means
    # the value at the end of the previous completed cycle, read from Layer 0's sealed in-memory
    # PreviousCycleSnapshot. Staging accepts True only on a FormulaStrategy input whose fact_type and
    # where exactly equal its owning FusionRule's produces/where, and only when that core formula's
    # validate_binding explicitly permits it (§5.8). It is therefore explicit self-memory, never a
    # generic one-cycle edge to another producer. After restart, Layer 0 pre-hydrates only after a
    # clean shutdown; an unclean first cycle yields available=False.

@dataclass(frozen=True)
class FusionRule:
    fusion_id: str
    inputs: tuple[FactRef, ...]    # order matters for PrecedenceStrategy, irrelevant otherwise
    strategy: FusionStrategy
    produces: str                  # fact_type of the derived HouseFact
    where: Location                 # the derived fact's own "destination location" — its
                                     # relationship to inputs' own "source locations" is
                                     # strategy-specific, not universal — §5.7
    stability: Window | Stability | None = None  # §5.2 — debounce/hysteresis on the *output*,
                                                   # applies regardless of which strategy produced
                                                   # it; not part of FusionStrategy itself
```

### 5.1 The five strategies

```python
@dataclass(frozen=True)
class DirectStrategy:
    pass   # 1:1 passthrough — relabels its one input's fact under a new fact_type; value and
           # location unchanged. Exactly one FusionRule.inputs entry, always (§5.7).

@dataclass(frozen=True)
class UnanimityStrategy:
    min_available: int
    # True only if every currently-available boolean input is True — resolved 2026-09-08, renamed and narrowed
    # from the earlier BooleanSetStrategy(mode: Literal["any", "all"]). "any" was found to be a pure
    # redundancy: WeightedQuorumStrategy(weight=1 for every input, threshold=1.0) produces the exact
    # same outcome in every availability scenario, since "at least one" never needs its bar to scale
    # with population size (see WeightedQuorumStrategy's own comment below). "all" (unanimity) could
    # *not* be expressed the same way: it requires the bar itself to track total_weight_considered,
    # which changes every cycle as inputs become available/unavailable (§5.5) — a fixed
    # WeightedQuorumStrategy.threshold cannot do this (one sensor going offline would make a fixed
    # numeric threshold permanently unreachable, even though every remaining input still agrees). This
    # is the one genuine case a linear weighted threshold cannot express, which is what still justifies
    # a separate strategy for it, renamed here to say plainly what it does now that it does only one
    # thing.
    #
    # min_available: mandatory floor on how many configured inputs must be available before this
    # strategy reports anything at all — see §5.5. A strict all-configured-input policy is expressed
    # explicitly as len(inputs); a smaller value is an explicit partial-availability policy. There is
    # no default that lets one surviving input silently speak for the rest.

@dataclass(frozen=True)
class WeightedQuorumStrategy:
    weights: dict[FactRef, float] = field(default_factory=dict)
    # Resolved 2026-09-05: a sparse override, not a second membership list. `FusionRule.inputs` (§5)
    # is the single source of truth for which inputs feed this strategy, for all five strategies
    # without exception — `weights` only overrides the default weight (1.0) for entries that need a
    # non-default one. A key in `weights` that is not also in the owning `FusionRule.inputs` is a
    # registration-time error, same discipline as §2.3's producer-uniqueness check; most
    # configurations need no entries here at all.
    threshold: float = 1.0
    min_available_weight: float = 0.0
    # a floor on total available weight (not configured weight) before this strategy reports
    # anything at all — see §5.5. Default 0.0 restates the general "empty population ->
    # available=False" rule with no extra requirement; a nonzero value is how a producer declares
    # "I don't trust a result computed from only a small fraction of my configured sensors" —
    # exactly the min_support-style completeness gate, kept separate from confidence itself
    # (Layer 1 §4.2), not blended into it.
    # a plain count-threshold ("at least N active") is this strategy with every weight = 1 — not a
    # separate strategy; "at least one active" ("any") is the same idiom at N=1 (weight=1 for every
    # input, threshold=1.0) — resolved 2026-09-08, this is why `UnanimityStrategy` above dropped its
    # own "any" mode instead of keeping two ways to say the same thing.
    #
    # Does *not* incorporate each input's own confidence/reliability into winning_weight/
    # total_weight_considered, by design, not by omission (resolved 2026-09-07): `weight` is already
    # the lever for "how much should this input count," declared once by whoever registers it — folding
    # a second, independent signal (a Sensor's own `reliability`, §3.2) into the same computation would
    # let it silently override the configured weight's own meaning (e.g. a low-reliability input could
    # flip the reached/not-reached outcome even though its weight said it should count fully), and
    # would duplicate a control the producer already has direct, explicit access to: register that
    # input with a lower `weight` instead. `UnanimityStrategy` (above) is the opposite case: it has no
    # `weight` field at all, so `combined_confidence` over each input's own confidence (§5.4) is its
    # *only* available way to express "trust this input less" — `WeightedQuorumStrategy` already has
    # that lever, so it doesn't need a second one.

@dataclass(frozen=True)
class PrecedenceStrategy:
    pass   # tries inputs in order, first Fact with a definitive (available) value wins — e.g.
           # a semantic resolver's own top-level resolution order, one layer up (§5.1 continued below for
           # workday_entity, which needs care not to be misread as a flat 5-way chain)

@dataclass(frozen=True)
class PhysicalEvidenceBinding:
    input_index: int
    role: Literal["primary", "supporting"]
    true_weight: float
    false_weight: float
    required_for_false: bool

@dataclass(frozen=True)
class CompiledFormulaConfiguration:
    pass  # immutable core-internal object; never serialized or accepted from admin configuration

@dataclass(frozen=True)
class NoFormulaConfiguration(CompiledFormulaConfiguration):
    pass

@dataclass(frozen=True)
class PhysicalEvidenceWeightedConfig(CompiledFormulaConfiguration):
    bindings: tuple[PhysicalEvidenceBinding, ...]
    true_threshold: float
    false_threshold: float

@dataclass(frozen=True)
class ResolvedPhysicalEvidenceBinding:
    binding: PhysicalEvidenceBinding
    admission: PhysicalEvidenceAdmission  # resolved from the staged Sensor, never repeated in JSON
    correlation_group: str                # resolved from the staged Sensor, never an HA entity id

@dataclass(frozen=True)
class ResolvedPhysicalEvidencePlan(CompiledFormulaConfiguration):
    bindings: tuple[ResolvedPhysicalEvidenceBinding, ...]
    true_threshold: float
    false_threshold: float

JsonScalar = str | int | float | bool | None
JsonValue = JsonScalar | tuple["JsonValue", ...] | Mapping[str, "JsonValue"]
FormulaConfigurationPayload = Mapping[str, JsonValue] | None

@dataclass(frozen=True)
class FormulaStrategy:
    formula_id: str
    configuration: FormulaConfigurationPayload = None  # canonical JSON object, compiled at staging (§5.3)
    # Closes the "genuine calculation" gap the other four don't cover (Heating's Season derived from
    # outdoor_temp with hysteresis; a future "effective outdoor temperature" from temp+wind+humidity)
    # — carries no calculation logic itself, only a reference into a separate, core-team-curated
    # formula registry (§5.3), plus that formula's canonical JSON configuration payload where one is
    # required. Its declared confidence mode determines the output/result contract, so a new formula
    # never requires reopening a configuration union or any code that pattern-matches on it.
    # Resolved 2026-09-02, v3_backlog.md, closing AR-4.

FusionStrategy = (
    DirectStrategy | UnanimityStrategy | WeightedQuorumStrategy | PrecedenceStrategy | FormulaStrategy
)
```

**Boolean vote contract — resolved 2026-09-08.** `UnanimityStrategy` and
`WeightedQuorumStrategy` are boolean strategies: every `available=True` input they consider must have
an exact `bool` value. `True` is the sole vote "for"; `False` is the sole vote "against". This is
an exact-type rule, not language truthiness: `0`, `1`, `"on"`, `"off"`, `None`, and every structured
`EvidenceValue` are invalid votes even where a host language would coerce one of them to boolean.
Both strategies always produce a boolean value when they produce a value at all.

An `available=True` input whose value is not an exact `bool` is a configuration/type mismatch at
evaluation time. The fusion produces `available=False`/`confidence=None` for that cycle and raises a
Layer 0 §10 producer diagnostic identifying the fusion and offending `FactRef`. It is deliberately not
coerced to `False` and not silently excluded: either would convert an invalid producer contract into
a plausible but wrong vote. This check is necessarily at evaluation time because `FactRef` addresses
the generic `HouseFact` contract, whose value shape can depend on the source's current interpretation
or an upstream formula; registration still catches every structural invariant it can know statically.

A closed union of five — not an open-ended plugin registry (an earlier draft of the architecture
recap described it as one; corrected, `v3_backlog.md`, AR-4 follow-up). Exhaustive pattern-matching
on `FusionStrategy` is a real property every consumer can rely on; the one extension point is
`FormulaStrategy`'s own registry (§5.3), not the union itself.

**`workday_entity`, worked through precisely — two mechanisms at two levels, not one flat chain.**
The recurring shorthand for this case ("office > day_off > holiday > wfh > raw entity") reads like a
single 5-way `PrecedenceStrategy` and is easy to misimplement as one. It isn't:
`CalendarInterpretation` (§4) composes one `KeywordClassifier` — multiple categories handled by **one**
`Sensor`, with that classifier's `priority_order` breaking ties when one event's text matches more than
one category's keywords. `PrecedenceStrategy` solves a different problem — falling back to a different
*Sensor* when one has nothing to say — not classifying ambiguity within one. The correct shape is
**one** `Sensor` with a `CalendarInterpretation(classifier=KeywordClassifier(...))` whose classifier
resolves office/day_off/holiday/wfh internally, and **one**
`FusionRule(strategy=PrecedenceStrategy())` with
exactly two `inputs`: that calendar-derived `Sensor`'s `FactRef`, then the raw `workday_entity`
`Sensor`'s `FactRef` as the fallback when the calendar `Sensor` produces no match (`available=False`)
at all. Four Sensors feeding a flat 5-item precedence chain would work mechanically too, but would leave
the calendar classifier's `priority_order` doing nothing for this case — a sign the modeling is wrong,
not just a stylistic choice between two equally-valid shapes.

### 5.2 Stability is orthogonal to strategy

Dwell/hysteresis (`FusionRule.stability`) applies to the **output**'s stability over time,
independent of which strategy produced it — debounce and hysteresis are a property of *any* derived
fact settling before it's trusted, not specific to one combination method. It composes with all five
strategies identically; `FusionStrategy` itself carries no timing concept.

**Asymmetric by default need, not just by option — a single `Window` cannot express "instant on,
debounced off."** A room's light triggered by presence must turn on the instant presence is
detected, never after a dwell delay (the room would sit dark for no reason); the same fact should
often *not* revert to vacant on the first gap in motion, to avoid flicker from an ordinary pause.
This asymmetry is already real and working in today's code (`on_dwell_s=0`, `off_dwell_s=120s` for
room occupancy) — a single symmetric `stability: Window` would either delay the light turning on
(reintroducing exactly the problem it must not have) or drop hysteresis on the off-transition
entirely. For strategies with a natural true/false polarity (`UnanimityStrategy`,
`WeightedQuorumStrategy` used with a boolean threshold):

```python
@dataclass(frozen=True)
class Stability:
    to_true: Window | None = None    # e.g. None — a presence-triggered light turns on instantly
    to_false: Window | None = None   # e.g. Window(seconds=120) — debounce the off-transition
    unavailable_grace: Window | None = None
                                      # None: emit unavailable immediately. Otherwise, retain the last
                                      # committed available output only for this bounded interval when
                                      # the candidate becomes unavailable; never completes an old dwell.
```

`FusionRule.stability: Window | Stability | None` — a plain `Window` (or `None`, no dwell at all)
still covers strategies without a boolean polarity (`FormulaStrategy`'s numeric output settling,
`DirectStrategy`/`PrecedenceStrategy` passing through a non-boolean value) with symmetric dwell in
both directions; `Stability` is available specifically where "toward more active" and "toward less
active" are genuinely different questions. Not generalized further (e.g. per-transition dwell across
an N-valued bucket label) — no concrete need for that exists today; the same discipline already
applied to `FusionStrategy`'s own five members, add complexity when a real case demands it, not ahead
of one.

`unavailable_grace` is intentionally available only on `Stability`, where the output has boolean
polarity and a user-visible continuity benefit has been established. Its default is `None`: no
grace, immediate unavailable. A rule that needs it opts in with a positive `Window` (room occupancy
may begin with `30s`); a security-critical rule leaves it unset. A plain symmetric `Window` has no
availability grace.

**The mechanism, concretely — not just "debounce happens," but how.** Every cycle, a `FusionRule`
computes its raw candidate from its current `inputs` per its strategy, exactly as if
`stability` were absent. Value dwell compares only two **available** values;
publication compares the candidate's complete Layer-0
`FactChangeFingerprint` with the last derived `HouseFact` this `FusionRule`
actually committed. An unavailable fact has no value to compare:

The associated control state is a Layer-2-owned, O(1)-indexed `FusionRuleRuntimeState` keyed by
`fusion_id`: pending value/since/due, availability-grace since/due, and the generation/token of each
armed deadline. It is ephemeral and never enters Layer 0's short-term history buffer, Persistence, or
a checkpoint. Layer 0 owns only the corresponding `AtJob`; its callback returns to the Layer-2
evaluator with the token so a superseded deadline cannot commit stale state. This preserves a strict
boundary: the Layer-0 buffer answers historical `Window` queries over `HouseFact`s, while Layer 2
owns its own per-fusion control state. Restart and impacted registry reload discard this state; the
latter does so only for its §2.5 impact set.

- If the raw candidate is `available=False`, first cancel any pending `to_true`/`to_false` transition:
  that transition was supported by evidence no longer available and must never commit later. When
  `unavailable_grace` is configured and the last committed output is available, start or continue one
  ephemeral availability-grace record `(last_committed_output, unavailable_since, due)` and arm one
  Layer-0 `AtJob` for `due`. During this interval the committed output remains the rule's deliberate
  temporal result; no per-cycle fact write occurs. If a fresh available candidate arrives first,
  cancel the job and grace record, then process that candidate under the ordinary rules below. If the
  job reaches `due` while the candidate is still unavailable, commit exactly one
  `available=False`/`confidence=None` fact and clear the grace record. With no grace, or no prior
  available committed output, commit that unavailable fact immediately. Grace records are ephemeral:
  reload impact invalidation and every restart cancel them rather than extending stale output.

- If the candidate and last committed output are both available and their
  values match, cancel any pending directional transition and invalidate its
  deadline token. Returning to the committed value withdraws the candidate
  that justified the dwell. Then compare their complete
  `FactChangeFingerprint`s: if confidence or stable source/route changed,
  commit the current candidate in this cycle without a new value dwell;
  otherwise emit no new fact. A callback already queued with the old token is
  harmless. If the last committed output is unavailable, do not compare its
  undefined value: the available candidate follows its ordinary directional
  window below, including a fresh dwell where configured.

For an available candidate, determine its applicable directional window *before* creating pending
state. The two cases are deliberately different:

- **No dwell (`None`) is a same-cycle fast path.** If the available candidate differs from the last
  available committed value, or reacquires availability, and its applicable window is `None`
  (including `FusionRule.stability=None`), cancel any stale
  pending deadline and commit it in this same evaluation. `None` means no required stability time, not
  "wait until a later evaluation". This is what makes `Stability(to_true=None, ... )` genuinely
  instant-on for occupancy/presence and avoids an artificial extra-cycle latency.
- **A positive dwell is one verified deadline, not polling.** Dwell and grace deadlines use
  Layer-0 `AtJob.basis="elapsed"`. If the candidate differs and its window
  is positive, replace any pending transition toward another value, record
  `(pending_value, pending_since, due=pending_since+window, token, generation)`, and arm exactly one
  Layer-0 `AtJob` for `due`. A subsequent input-driven evaluation that still sees that same candidate
  retains the existing deadline; it never extends the dwell merely because another cycle occurred. If
  it instead sees the committed value, a different candidate, or unavailability, it cancels the
  deadline and discards or replaces the pending transition as applicable.

At its deadline, a dwell `AtJob` triggers a generation- and token-checked, targeted evaluation of that
fusion and its current-cycle dependents against the latest in-memory input facts. It performs no HA,
network, or Persistence read and never commits the candidate captured at arm time blindly. Only if the
freshly recomputed candidate is still available, equal to `pending_value`, and the token/generation
still match may it commit the fresh complete value/confidence/source route and clear pending state.
An epistemic change while the same value is pending does not restart its
dwell; the deadline publishes the then-current fingerprint. Thus the transition
occurs as soon as the configured dwell elapses even without an unrelated HA event or periodic fallback,
while a stale callback cannot write a value that later evidence has withdrawn. Pending state is
ephemeral and deliberately not restart-safe: a fresh restart begins a full dwell period before any
positive-dwell transition can commit, consistent with Recovery's `startup_recovery` caution (Layer 0
§7).

The diagnostic surface exposes every pending dwell and active availability grace with fusion id, due
instant, token/generation, retained or pending value, and unavailable `FactRef`s where applicable.
Entering, replacing, cancelling, and expiring either state are diagnostic transitions, not per-cycle
durable event facts; each uses at most one deadline `AtJob`, avoids polling, and keeps the hot path
constant-time.

### 5.3 The formula registry

```python
FormulaId = str   # e.g. "heating.season_hysteresis", "external.effective_outdoor_temperature",
                   # "physical_evidence.weighted_evidence"
FormulaImplementationVersion = str  # non-empty, core-maintained semantic implementation version
FormulaConfidenceMode = Literal["continuous", "categorical", "inherit_input"]

@dataclass(frozen=True)
class ContinuousFormulaResult:
    value: float
    dispersion: float

@dataclass(frozen=True)
class CategoricalFormulaResult:
    value: EvidenceValue
    support: float
    total: float
    continued: bool = False  # CA4-204: True only for the physical-evidence room shape's
                             # continuation (step 3); Layer 2 records it as
                             # Provenance.evidence["continued"] = True

@dataclass(frozen=True)
class InheritedFormulaResult:
    value: EvidenceValue
    confidence_input_index: int  # zero-based index into the configured input sequence; selected fact
                                 # must itself be available

FormulaResult = ContinuousFormulaResult | CategoricalFormulaResult | InheritedFormulaResult
FormulaConfigurationCompiler = Callable[[FormulaConfigurationPayload], CompiledFormulaConfiguration]
@dataclass(frozen=True)
class StagedFormulaInput:                # read-only staged facts about one FusionRule input (CA4-162)
    contract: FactValueContract | None     # None exactly for a channel input (CA4-222)
    producer_kind: Literal["sensor", "fusion", "core", "extension"]
    producer_id: str
    physical_evidence_admission: PhysicalEvidenceAdmission | None  # a Sensor's evidence profile only
    physical_evidence_vacancy: PhysicalEvidenceVacancy | None      # a Sensor's evidence profile only
    correlation_group: str | None                                   # a Sensor's evidence profile only
    channel: "StagedChannelInput | None" = None                     # a channel input only (CA4-222)

@dataclass(frozen=True)
class StagedChannelInput:                # CA4-222: one registered channel read as a formula input
    actuator_id: str
    controlled_channel: str
    channel_kind: str
    observable_state_contract_id: str
    facets: tuple[str, ...]              # the observable-state contract's declared facet keys

@dataclass(frozen=True)
class FormulaServingRole:                # CA4-222: the adopted Layer-3 artifact a formula reads
    role_id: str
    learning_kind_id: str                # core Layer-3 learning kind/profile that produces it
    result_schema_id: str                # e.g. "environmental_response.v1"

# FrozenTopologyView: the candidate Topology, frozen for staging. Closed reads only: an opening by
# id (owner room, CompassOrientation, other_side, kind) and the view's fingerprint; no open query.

FormulaBindingValidator = Callable[
    ["FusionRule", FormulaStrategy, CompiledFormulaConfiguration, tuple[StagedFormulaInput, ...],
     "FrozenTopologyView"],
    "ResolvedFormulaPlan",
]

FormulaOutputDeclarer = Callable[
    [CompiledFormulaConfiguration, tuple[FactValueContract | None, ...]], FactValueContract
]  # None at every previous_cycle self-reference position

@dataclass(frozen=True)
class ResolvedFormulaPlan:
    configuration: CompiledFormulaConfiguration   # unchanged or enriched (below)
    output_contract: FactValueContract            # exactly the declared contract of step 2 (below)

@dataclass(frozen=True)
class RegisteredFormula:
    formula_id: FormulaId
    implementation_version: FormulaImplementationVersion
    min_inputs: int                                                     # formula-specific — Season's
                                                                          # hysteresis needs 1, an
                                                                          # "effective temperature"
                                                                          # might need 2 of 3
    confidence_mode: FormulaConfidenceMode
    compile_configuration: FormulaConfigurationCompiler  # pure staging-time JSON decoder/validator
    declare_output_contract: FormulaOutputDeclarer  # pure: compiled config + non-self input contracts
                                                    # -> the output FactValueContract (CA4-156)
    validate_binding: FormulaBindingValidator  # pure staging-time check of inputs, order, output,
                                               # previous_cycle use; returns immutable resolved plan
    compute: Callable[[Sequence[HouseFact], CompiledFormulaConfiguration], FormulaResult | None]
                                                                    # receives every configured input in
                                                                    # FusionRule.inputs order, including
                                                                    # available=False facts, and only the
                                                                    # registered formula's staging-compiled config
    scale: float | None = None  # required only for confidence_mode="continuous"
    floor: float | None = None  # required only for confidence_mode="continuous"
    configuration_type: type | None = None  # CA4-214: frozen dataclass whose Layer 8 §6.2 JSON
                                            # image is the configuration; None: no configuration
    serving_role: FormulaServingRole | None = None  # CA4-222: compute also receives `served`
```

`configuration_type` describes the shape `compile_configuration` accepts, for presentation only
(Layer 8 §6.6 "Formula configurations"); `compile_configuration` stays the validator. Its field
defaults are the configuration defaults. A registration whose `configuration_type` JSON image
differs from what its compiler accepts is a core defect caught by the formula's tests, not a
runtime path.

**Channel inputs (CA4-222).** A `FactRef` to an `actuator.channel_state.<digest>` fact (Layer 0
§5.1.1.1) is a formula input only at a position the formula's validator explicitly permits for a
channel. That fact has no Layer-1 `FactValueContract`; staging resolves it to its registered
`(actuator_id, controlled_channel)`, as Layer 3's `observed_actuator_channel_state` slot does
(Layer 3 §4.8.2), and supplies `StagedFormulaInput(contract=None, producer_kind="core",
producer_id="layer0.channel_observation", channel=StagedChannelInput(...))`. Step 2 receives `None`
at that position, as at a self-reference. The validator checks the channel kind and that every
facet it reads belongs to the observable-state contract. `compute` receives the channel's
current-cycle state fact and reads only the declared facets of `observed_facets`,
`changed_facets` and the fact's `when`; `origin` is never read as causal evidence. No other
strategy or formula accepts a channel input, and a Layer-7 slot cannot bind one. A missing or
changed channel is a `breaking` impact on the rule (Layer 0 §4.7).

**Serving roles (CA4-222).** A formula may declare one `FormulaServingRole`. Its `FusionRule` then
names one staged Layer-3 learning instance of that kind; staging checks its kind, result schema and
subject, and rejects an unknown or mismatched instance. The revision the rule reads is selected by
the Layer-2 serving adoption chain (Layer 3 §4.9); it is serving state, not configuration, and
enters neither the definition nor the execution semantic fingerprint. Such a formula is called as
`compute(inputs, configuration, served)`, where `served` is the adopted revision's validated
immutable payload, or `None` when no revision is adopted or the adopted one is not currently
eligible (withdrawn, degraded, stale, unavailable after restart, or outside its
`operating_envelope`); with `None` the formula computes from its staged seed. Every other formula
keeps the two-argument call. The read is an in-memory lookup of an immutable payload: it adds no
I/O to the cycle and is not a cycle signal (Layer 3 §6.3).

The **Formula Registry** is a core-owned immutable catalog, constructed once during integration
bootstrap before any `RegistryGeneration` is staged. Core modules call `register(RegisteredFormula)`
only while this catalog is being built; duplicate `formula_id`, an empty version, or a registration
after `freeze()` aborts startup. `freeze()` exposes an immutable `formula_id -> RegisteredFormula`
map; `resolve(formula_id)` is O(1), has no I/O, lock acquisition, dynamic import, or extension callback,
and is the only lookup the evaluator performs. There is no admin, service, or extension registration
surface.

`implementation_version` is an explicit semantic version maintained with the core formula. Any change
that can alter configuration compilation, `compute`, or binding-validation behavior must bump it;
cosmetic/internal changes that cannot alter any of those need not. The compiler, callable, and validator
are runtime code and are never serialized. The candidate `RegistryGeneration` stores only the resolved
`formula_id`, `implementation_version`, and canonical configuration JSON alongside the `FusionRule`
definition; its active in-memory plan additionally holds the formula's validated, resolved compiled
configuration. On
startup after a code upgrade, staging compares that resolved pair and payload with the active generation:
a difference follows §2.5's selective impact path, never a live replacement of a formula during a cycle.

`FormulaStrategy.configuration` is either `None` or a canonical JSON object under Layer 1's shared
RFC-8785 rule: string keys are unique and sorted as raw UTF-16 code-unit sequences; arrays preserve
their declared order; numbers are finite; nesting is at most 8; and the UTF-8 serialization is at most
16 KiB. It is configuration data, not Layer 1 `EvidenceValue`: formula
configuration may legitimately contain an ordered array of binding objects. During staging, after
`resolve`, the registry first calls the formula's pure `compile_configuration(payload)`, then passes its
immutable result through a fixed, acyclic order (CA4-156). (1) `compile_configuration(payload)`.
(2) `declare_output_contract(compiled_configuration, partial_contracts)`, where `partial_contracts`
holds each non-self input's staged `FactValueContract` (§2.3) in `FusionRule.inputs` order and
`None` at a `previous_cycle` self-reference; it never sees the self contract and never a runtime
value. (3) `validate_binding(fusion_rule, formula_strategy, compiled_configuration, inputs,
topology)`, where each `StagedFormulaInput.contract` equals `partial_contracts` with each self
position replaced by the step-2 contract (a self input's other fields name the rule itself), and
`topology` is the frozen candidate `FrozenTopologyView` (CA4-162). These two values are the
validator's only access to staged metadata; it cannot query the registry. The validator may reject, or enrich the configuration, but cannot
change the output contract: the final `ResolvedFormulaPlan.output_contract` is the step-2 contract.
The self edge is `previous_cycle` and is excluded from the Fusion DAG's topological order (§5.6),
so step 2 depends only on already-derived contracts.
Together they must reject every semantic mismatch knowable before evaluation: JSON shape/fields/values,
input count/order and fact-type contract, output `produces`/`where`, and every `previous_cycle` input
unless it exactly self-references that FusionRule and this formula explicitly permits its
position/count, plus the formula's exact compiled configuration type. Neither may read HA,
Persistence, or mutable runtime state. A failed compiler or validator rejects the whole candidate
generation; parsing is never deferred to a diagnostic from `compute` on a user-facing cycle, and
`compute` never parses JSON.

**Formula result and confidence contract — resolved 2026-09-08.** `confidence_mode` is declared by
the core-team-owned registry entry, never inferred from a formula's name or its incidental Python
return type:

- `continuous` requires a `ContinuousFormulaResult`: `value` is a finite numeric measurement (a
  `float`, never `bool`) and `dispersion` is its non-negative spread. The entry must supply
  `scale`/`floor`, and its confidence is `continuous_confidence(dispersion, scale, floor)`.
- `categorical` requires a `CategoricalFormulaResult`: `value` is any `EvidenceValue`; `support` and
  `total` are the formula's explicitly defined evidence population for the reported category. Its
  confidence is `categorical_confidence(support, total)`, so `total > 0` and
  `0 <= support <= total` are mandatory.
- `inherit_input` requires an `InheritedFormulaResult`: `confidence_input_index` is a zero-based
  index into the configured `FusionRule.inputs` sequence passed to `compute`; the referenced fact
  must be `available=True`, and the result inherits that fact's confidence unchanged. This is for
  deterministic transforms/classifications with no honest
  dispersion or support population to manufacture, such as `heating.season_hysteresis` derived from
  a temperature input.

`scale` and `floor` are required for `continuous` and prohibited for the other two modes. A result
whose variant does not match `confidence_mode`, an out-of-range categorical population, a non-finite
continuous value/dispersion, or an invalid inherited-input index is a formula-contract violation: the
fusion returns `available=False`/`confidence=None` for that cycle and emits a Layer 0 §10 producer
diagnostic. Every result value remains subject to Layer 1's ordinary `EvidenceValue` validation; a
formula never gets an `Any` escape hatch. These are constant-time in-memory validations, so they do
not change §2.2's hot-path I/O contract.

`compute` receives **every** input declared by the owning `FusionRule`, in exactly the declared order,
including facts with `available=False`; it therefore sees the difference between a definitive `False`
and a sensor that supplied no trustworthy observation. `min_inputs` counts only the available members
of that same fixed sequence. Below the floor, the derived `HouseFact` is `available=False` without
calling `compute`; at or above it, the formula itself decides whether the particular unavailable
members permit a sound result. This is essential for asymmetric evidence such as room occupancy: a
positive PIR may establish presence while another sensor is unavailable, but that unavailable sensor
must remain visible before the formula declares the room vacant. The ordered sequence is supplied
from already resolved facts only; it adds no I/O, lookup, or allocation proportional to history on
the hot path.

`compute` returns `None`, not a degenerate tuple, when it cannot produce a value from the complete
input sequence it was given — for example, enough inputs are available by count but the particular
combination remains contradictory or insufficient for the formula's own safety rule. Either path —
the `min_inputs` gate or `compute` returning `None` — ends the same way: `available=False`, with no
confidence function called.

#### Generic numeric hysteresis condition

The core registers `numeric.hysteresis_condition.v1` with separate
`implementation_version="1"` as a closed, reusable `FormulaStrategy`
configuration. It takes exactly two ordered inputs: one
current-cycle canonical numeric state `FactRef`, then its own boolean output
with `previous_cycle=True`; it produces a boolean state at the numeric input's
`Location`. Its configuration has exactly `source_unit`, `direction` (`above`
or `below`), `entry_threshold`, and `exit_threshold`. The compiler requires
finite, non-boolean thresholds and rejects extra fields. The binding validator
declares a `boolean` output contract at step 2 regardless of inputs; its validator requires the
declared canonical unit to equal the numeric source claim's unit (its input
`FactValueContract.canonical_unit`) and the self input's contract to be that `boolean`, the same Location, and the permitted self-memory
position. For `above`, entry must exceed exit; for `below`, entry must be less
than exit. All parameters and the formula implementation version enter the
ordinary fusion fingerprint. There is no resident-supplied expression or
runtime registry lookup.

For `above`, a current value `>= entry_threshold` yields `True`, a value
`<= exit_threshold` yields `False`, and a value strictly between them retains
the available previous boolean output. For `below`, reverse the inequalities:
`<= entry_threshold` yields `True`, `>= exit_threshold` yields `False`, and
the middle retains the previous boolean. An unavailable, stale, invalid or
wrong-unit current value yields `available=False`, never a remembered value.
When previous-cycle memory is unavailable or invalid and the current value is
between thresholds, the output is unavailable until an entry or exit boundary
establishes it. This includes first startup and unclean recovery; a clean
restart may use only the matching pre-hydrated previous-cycle snapshot (§5.8).
The entry uses `min_inputs=1` and `confidence_mode="inherit_input"`.
At an entry or exit boundary it inherits the numeric source's confidence;
inside the band, with valid memory, it chooses the lower confidence of the
current numeric source and previous boolean output, breaking a tie toward
the numeric source. This uses the existing `InheritedFormulaResult` input
index and cannot increase confidence by remembering a less certain state. Its
`FusionRule.stability` is `None` when used as a Reaction trigger: any action
dwell belongs to Layer 5 and must not be counted again here.

For irradiance-triggered `environment.solar_shading`, staging binds one such
boolean output to the `environment.incident_solar_exposure.<solar_binding_id>`
fact from `environment.solar_incidence.v1` in `incident_irradiance` mode for
the subject opening. Layer 5 consumes this exact output as its qualifying
condition. Initial V3 registers no Layer-3 solar-exposure-fraction profile
(Layer 3 §4.4); a future one, if registered, must bind its episode and
`FutureStateFractionOutcome` to this same boolean state stream. Entry/exit
thresholds therefore have one staged owner in the Layer-2 formula, rather
than independent copies in the Reaction and a learner. The geometry-only proxy is rejected for this binding.

#### Generic numeric difference

The core registers `numeric.difference.v1` with `implementation_version="1"`. It takes exactly two
ordered current-cycle canonical numeric state `FactRef`s, `minuend` then `subtrahend`, and produces
one numeric state `minuend - subtrahend` at the minuend's `Location` (§5.7's formula-declared
destination). Its configuration has exactly
`source_unit`; it declares `numeric(source_unit)` as output contract at step 2 from configuration,
and its validator requires both input contracts to be `numeric` with that canonical unit,
and rejects extra fields or a previous-cycle input. The entry uses `min_inputs=2` and
`confidence_mode="inherit_input"`, inheriting the lower confidence of the two inputs, ties toward the
minuend. Either input unavailable, stale, invalid or in the wrong unit yields `available=False`; no
value is remembered. Typical uses are the indoor-minus-outdoor temperature or humidity-ratio
difference that a `numeric.hysteresis_condition.v1` then turns into a Reaction trigger, so a Reaction
never computes a derived quantity inline (Layer 5 §5.1).

#### Light compensation (CA4-222)

The core registers `illuminance.light_compensation.v1` with `implementation_version="1"` and a
serving role for the Layer-3 `light_contribution` profile artifact (`environmental_response.v1`,
Layer 3 §4.8). Its inputs, in order, are exactly: one current-cycle numeric state with canonical
unit `lx` (the reading); one or more channel inputs with `channel_kind="light"` and a `power` facet
at the reading's Room; and last its own previous-cycle self input. Its configuration has exactly
`source_unit` (`"lx"`) and `ceiling_lx` (`None` or a finite positive number). It declares
`numeric(lx)` at the reading's `Location`, with `min_inputs=1` and
`confidence_mode="inherit_input"` (the reading). `compute`:

1. An unavailable, stale, invalid or wrong-unit reading yields `available=False`; no value is
   remembered.
2. If the reading's `when` is earlier than the latest `when` among the channel inputs whose
   `changed_facets` include `power` or `brightness`, the reading predates the current light state:
   the result is the self input's previous value when it is available, otherwise
   `available=False`.
3. The lit set is the channels whose current `power` is `true`, each with its current brightness
   band when its contract has a `brightness` facet (bands declared by the profile). An unavailable
   channel counts as not lit: it is left uncompensated, never guessed.
4. The contribution is `0` when `served` is `None` or the lit set is empty. Otherwise it is the
   estimate of the cell for exactly the lit set; else the sum over the partition of the lit set
   into disjoint learned sets with the fewest sets (ties broken by canonical set order); else `0`.
   A cell estimate is its `response_delta_p50` at the shortest profile horizon with an eligible
   estimate: an `on` cell's value, or the negated value of the `off` cell of the same set. A cell
   below `0` or above `ceiling_lx` is unusable. Summation is this formula's declared additive
   physics for light; Layer 3 never interpolates or borrows between cells.
5. The value is `max(0, reading - contribution)`.

Before any adoption the value equals the reading, so binding the compensated fact is never worse
than binding the reading. The hysteresis that feeds `ambient_dark` may read it (Layer 5 §3.2).

#### Environmental formula configurations

The core registers `environment.solar_incidence.v1` with one closed
configuration object: `opening_id`, `solar_binding_id`, and `mode` equal to
`geometry_proxy` or `incident_irradiance`. Its pure compiler rejects extra
fields; its binding validator resolves the registered opening and its
orientation from the `FrozenTopologyView` argument (CA4-162). The frozen core compass-azimuth mapping
covers Layer 1's closed `CompassOrientation` (`north` … `northwest`) and maps
it to 0, π/4, π/2, 3π/4, π, 5π/4, 3π/2, or 7π/4 radians clockwise from north. Its version and the exact opening/topology fingerprint
enter the compiled configuration. The first mode requires current
`external.solar_elevation` and
`external.solar_azimuth` inputs at `casa` and produces a dimensionless
`environment.solar_incidence_proxy.<solar_binding_id>` at the opening's room.
The second additionally requires typed direct-normal and diffuse irradiance
inputs and produces W/m²
`environment.incident_solar_exposure.<solar_binding_id>`. The stable output
suffix resolves to exactly that opening; an unknown opening, incompatible
room, duplicate binding/output claim, missing orientation or wrong input
unit/shape rejects staging. Both solar-angle facts use canonical radians
with the same north/clockwise azimuth convention (§3.6). A Topology change invalidates the compiled
formula and dependent learning definitions. Evaluation uses only the frozen
orientation and current typed inputs, never a Topology lookup or HA metadata.
The geometry/irradiance interpretation is exactly Layer 3 §4.8.2; no proxy
is mislabeled irradiance. The geometric direct component is exactly zero
when the current solar elevation is at or below the horizon; the descriptor
cannot infer daylight from an opening's azimuth alone.

The core registers `environment.humidity_ratio.v1` with one closed pressure
source choice. `pressure_source="fact"` requires a staged pressure `FactRef`
as the third input, in canonical pascals; it forbids a reference-pressure
value. `pressure_source="reference"` instead requires one developer-declared
finite positive `reference_pressure_pa` and forbids a pressure input. Both
forms require temperature and relative-humidity inputs in their canonical
units, exactly one output
`environment.humidity_ratio.<humidity_binding_id>` in kg water/kg dry air,
and a registered stable `humidity_binding_id` in the closed configuration.
The compiler/validator reject unknown fields, invalid source combinations,
unresolved refs, wrong location/unit, non-positive pressure or duplicate
claims. At runtime a required unavailable input, a pressure not greater
than computed vapor pressure, or a non-finite result returns `None`; no
reference-pressure fallback is taken in `fact` mode. The formula uses the
Layer-3 §4.8.3 psychrometric equation, not relative humidity as a substitute.

Both entries use `confidence_mode="inherit_input"`: after all required
inputs are available, the result inherits the lowest current input
confidence, with fixed input-order tie-breaking. Their `min_inputs` is two;
the compiled mode validator requires the additional inputs where declared,
and `compute` returns `None` if a required input is absent. Their compiled
configurations and exact formula implementation versions enter the ordinary
FusionRule execution fingerprint. The other Initial-V3 formulas keep
`configuration=None` unless their own core registration explicitly declares
another closed compiled type.

#### `physical_evidence.weighted_evidence`

This registered core formula has `confidence_mode="categorical"`, `min_inputs=1`, and requires one
configuration JSON object with exactly `bindings`, `true_threshold`, and `false_threshold`. Each
`bindings` entry has exactly `input_index`, `role`, `true_weight`, `false_weight`, and
`required_for_false`. Its `compile_configuration` validates this JSON and builds the internal typed
`PhysicalEvidenceWeightedConfig`. `validate_binding` then resolves `admission`, `vacancy` and
`correlation_group` from the corresponding `StagedFormulaInput` (CA4-162, CA4-204) into a
`ResolvedPhysicalEvidencePlan`, which enters the rule's execution fingerprint (§2.5).
Neither step nor `compute` consumes raw JSON. The admin therefore assigns a source's quality profile
once, in its Sensor registration, instead of copying it into every fusion that uses the source.

Its `validate_binding` permits exactly two shapes. The **room shape** exists only in the
core-generated rules of §2.6.1 (CA4-196): it produces `occupancy.physical` at a room from same-room
`occupancy.evidence.<kind>.<sensor_id>` inputs. The
**casa aggregate shape** exists only in the core-generated rule of §2.8.2 (CA4-194): it produces
`occupancy.physical` at `casa` from Room `occupancy.physical` inputs, casa
`occupancy.evidence.<kind>.<sensor_id>` inputs and core person evidence. For a Room
`occupancy.physical` input, the core supplies `admission="immediate"` and the correlation group
`room:<room_id>` in place of a Sensor profile; a Room input and a person input resolve
`vacancy="required"`. The room shape requires exactly one `previous_cycle=True` input, its own
self input (§5.8), as the last input and without a binding (CA4-204); the casa aggregate shape
permits none. Every referenced Sensor has the required evidence profile from §2.4,
and the one-to-one configuration binding/index contract is verified during staging. `<kind>` remains
opaque: a new normalized evidence kind needs a Sensor binding, not a formula-code change.

Only an available input whose `value` is exact `bool` participates. An available non-boolean input is
a formula-contract violation: this cycle returns `available=False` with a diagnostic, never Python
truthiness. Inputs are first reduced by `correlation_group`, before any role or weight is considered.
A group with both available `True` and `False` observations is conflicted and contributes no vote; a
non-conflicted group contributes at most one directional vote, using the largest weighted confidence
among members reporting that direction. Thus sibling entities, multiple outputs from one vision
pipeline, or readings known to share a failure mode can never manufacture an independent quorum.

For each retained directional group vote, let `c` be the selected fact's non-`None` provenance
confidence. Its group-wide staged profile supplies the corresponding `true_weight`, `false_weight`,
role, admission, and required-for-false setting. A `True` contributes `true_weight * c` to
`true_score`; a `False` contributes `false_weight * c` to `false_score`. The formula returns:

1. `value=True` when at least one available, non-conflicted `primary` input with
   `admission="immediate"` is `True`, or `true_score >= true_threshold`.
2. `value=False` only when step 1 did not apply, no retained group vote is `True`, no group is
   conflicted, and either a group with `vacancy="sufficient"` votes `False` (the vacancy shortcut,
   CA4-204), or every `required_for_false` group is represented by an available non-conflicted
   `False` vote and `false_score >= false_threshold`. In both shapes every binding is required for
   false, so the two added conditions change nothing for the second path.
3. Room shape only (CA4-204): when steps 1 and 2 did not apply, no group is conflicted, at least one
   group vote is retained, and the self input is available, the value of the self input with
   `continued=True`.
4. `None` in every other case, producing `available=False`.

`primary` describes the configured fusion role, while `admission` constrains what the Sensor is ever
allowed to do: a `corroborating` source may be a weighted supporting vote but can never take the
immediate-primary shortcut. Staging additionally prevents a single corroborating group from meeting
an instant true threshold; it must have either an independent quorum or the rule's positive true
confirmation dwell. For a `True` result, categorical `support` is `true_score`; for `False`, it is
`false_score`, also through the vacancy shortcut. For a continued result, `support` is the score
of the retained votes in the continued direction (`true_score` when continuing `True`,
`false_score` when continuing `False`), so a continuation without an agreeing vote has confidence
zero. In both cases categorical `total` is the sum of the configured
directional weights of every retained, non-conflicted group vote **before**
multiplication by that group's selected fact confidence: use `true_weight` for
a `True` vote and `false_weight` for a `False` vote. The selected group's
confidence must be finite and in `[0, 1]`, so `0 <= support <= total` even
when weights exceed 1. A produced `True` always has `total > 0`, including
the immediate-primary case with confidence zero; a produced `False` reaches
a positive `false_threshold` or retains a `sufficient` vote with `false_weight > 0`, and a
continued result retains at least one vote with a positive weight, so both also have `total > 0`. The formula
calls Layer 1's categorical confidence only after these conditions hold.
For example, a sole immediate primary with `true_weight=2` and confidence
`0.2` produces `True` with `support=0.4`, `total=2`, confidence `0.2`;
confidence zero produces `support=0`, `total=2`, confidence zero. An
independent `False` vote with `false_weight=1`, confidence 1 changes the
first case to `support=0.4`, `total=3`, confidence `0.4/3` when the immediate
primary still selects `True`. Two correlated same-direction inputs yield
only the selected group's one weight in `total`; contradictory observations
in one group yield no vote. An unavailable input contributes neither
fabricated evidence nor a fake `False`. The formula has no dwell and no hidden retained state; its
only memory is the room shape's explicit self input (§5.8, CA4-204): `FusionRule.stability` remains the sole owner of
delayed exit and of the separate cross-strategy unavailable-grace policy (§5.2).

**Fast/confirmed use of one fusion.** When a physical conclusion has both
high-specificity and potentially noisy evidence, Initial V3 stages one
`physical_evidence.weighted_evidence` fusion over normalized Sensor evidence,
with one physical output. A true `primary` source explicitly admitted as
`immediate` takes the formula's same-cycle shortcut. Corroborating sources
have no shortcut: with `Stability(to_true=None, ...)`, no single
corroborating group may meet `true_threshold`; two or more independent
groups must jointly reach it. A setup has both routes only if at least two
staged, distinct corroborating groups can jointly reach the threshold
without any immediate source. Otherwise it has only the immediate route.
The one fusion owns the ordinary declared false stability. No intermediate
physical fact, FusionRule input to this formula, separate true dwell, or
special deadline is needed; the only FusionRule outputs this formula reads are
the Room `occupancy.physical` inputs of the casa aggregate shape. This recipe applies only to the two admitted
`occupancy.physical` shapes (room and casa aggregate); another physical boolean family
needs a reviewed new formula version. Other legal
formula configurations may still use an explicitly positive true dwell;
they are not this two-route recipe.

Core-team-curated, not admin-authored and not open to third parties — the same governance as
Layer 3's core learning-type registry (Layer 3 §4.1.1). A `FormulaStrategy(formula_id=...)` looks up its `RegisteredFormula` here; the registry can
grow through a core specification change without ever touching `FusionStrategy` or the code that pattern-matches on it. Mirrors
`NormalizationFusionRegistry`'s existing plugin pattern in the current codebase — not a new
mechanism, the same one, given an explicit home in this model.

### 5.4 Confidence per strategy — the mapping Layer 1 deferred here, now closed

Layer 1 (§4.2) owns three pure confidence functions and one non-computation option, and states that
*which* applies to a given producer is Layer 2's decision. Resolved for all five strategies:

| Strategy | Confidence treatment |
|---|---|
| `DirectStrategy` | Inherit — the single source's own `confidence`, unchanged. |
| `WeightedQuorumStrategy` | `categorical_confidence(winning_weight, total_weight_considered)` — the same-cycle votes *are* the "observations" (Layer 1 §4.2's `total_observations` is deliberately general for exactly this). Let `weight_for` be the total weight of inputs voting "for" (the side compared against `threshold`). **Resolved 2026-09-07 (corrected a self-referential formula found in review)**: `winning_weight = weight_for` when `weight_for >= threshold` (the threshold was reached — this is the weight actually backing the reported `True`); `winning_weight = total_weight_considered - weight_for` when it wasn't (the weight actually backing the reported `False` — the weight that did *not* vote for, never `weight_for` itself, which would report higher confidence for a near-miss than for a unanimous rejection). `total_weight_considered` excludes any `available=False` input entirely (§5.5). **The `False` branch has three distinguishable sub-cases — see below.** |
| `PrecedenceStrategy` | Inherit — the first definitive (available) source's own `confidence`; if every `inputs` entry is `available=False`, none wins and the derived fact is itself `available=False` (§5.5), following directly from the strategy's own definition. |
| `FormulaStrategy` | Determined mechanically by its `RegisteredFormula.confidence_mode` (§5.3): `continuous` calls `continuous_confidence`, `categorical` calls `categorical_confidence`, and `inherit_input` copies the declared available input's confidence unchanged. |
| `UnanimityStrategy` | `combined_confidence(...)` — see below, the one genuinely new case. |

**`WeightedQuorumStrategy`'s `False` branch collapses three distinguishable situations into the same
formula — worth naming explicitly, because one of them produces a confidence value that looks
alarming out of context (resolved 2026-09-08, second-audit finding).** `winning_weight =
total_weight_considered - weight_for` is correct arithmetic in all three; what differs is what the
result *means*:

- **Partial dissent** — some considered inputs voted "for," some didn't, `threshold` wasn't reached.
  `winning_weight` is the real weight of the dissenters; `confidence` scales with how much of the
  considered population actually disagrees. The ordinary case, already covered above.
- **Unanimous rejection** — no considered input voted "for" (`weight_for = 0`). `winning_weight =
  total_weight_considered`, `confidence = 1.0` — every available voice disagrees, maximal confidence
  in `False`. Also ordinary.
- **Unanimous non-dissent below a fixed threshold** — every considered input voted "for" (`weight_for
  = total_weight_considered`), yet `threshold` (an absolute bar, calibrated for the strategy's full
  configured population, not for whatever happens to be available this cycle) still isn't reached
  because availability has shrunk — e.g. 5 sensors at `weight=1` with `threshold=5.0`, 2 go
  `available=False`, the remaining 3 are unanimously "for," `weight_for = total_weight_considered =
  3`, `3 < 5` so `False` is reported anyway. `winning_weight = 0`, `confidence = 0.0`. **This is
  intentional, not a defect**: zero of the considered weight actually contradicts the opposite
  outcome — the reported `False` is an artifact of comparing a fixed bar against a shrunken
  population, not a judgment backed by any dissenting evidence. A `confidence` of `0.0` here is the
  honest signal: this `False` is exactly as untrustworthy as the evidence backing it, which is none.

A fixed `threshold` was a deliberate choice (§5.1 — an admin-configured absolute bar, unlike
`UnanimityStrategy`'s population-relative "all"), so this third sub-case is not a formula defect to
fix by rescaling `threshold` to the shrunken population — that would just turn `WeightedQuorumStrategy`
into a re-weighted `UnanimityStrategy` and erase the reason the two strategies coexist (§5.1's own
comment on why `UnanimityStrategy` can't be expressed as a fixed `WeightedQuorumStrategy` threshold,
and vice versa here). **Operational recommendation, not a structural requirement**: whoever sets
`threshold` close to the strategy's full configured weight should set `min_available_weight` (§5.5)
close to `threshold` too — that keeps the derived fact `available=False` once availability drops
enough to produce this sub-case, instead of emitting a `False` at `confidence=0.0` that a careless
consumer might mistake for an ordinary low-confidence reading rather than "don't trust this at all."

**`UnanimityStrategy`, worked out from Layer 1's `combined_confidence` (§4.2), by De Morgan symmetry
across the outcome branch** (two branches, not four — resolved 2026-09-08 alongside dropping the
"any" mode, §5.1: the "any" pair of branches this table used to carry is now
`WeightedQuorumStrategy`'s ordinary confidence treatment above, at `weight=1`/`threshold=1.0`):

- Outcome `True` (a conjunction — every considered source agreed): `combined_confidence` over **all**
  considered sources' `confidence`, `combinator="min"` — an AND is only as trustworthy as its weakest
  agreeing premise.
- Outcome `False` (equivalent to "at least one disagreed" — a disjunction over the dissenting
  sources): `combined_confidence` over the **dissenting** sources' `confidence`, `combinator="max"`.

### 5.5 `available=False` inputs and fusion strategies

For `DirectStrategy`, `UnanimityStrategy`, `WeightedQuorumStrategy`, and `PrecedenceStrategy`, an input
(whether `Sensor`- or `FusionRule`-produced, §5.6) with `available=False` (§3.2) is **excluded** from
whichever population feeds the strategy and its confidence computation — never treated as a `False`
vote for `UnanimityStrategy`, never contributing weight to `WeightedQuorumStrategy`'s total. If this
leaves nothing to combine, the derived `HouseFact` is itself `available=False`, and no confidence
function is called at all (Layer 1 §4.2's "no meaningful confidence for nothing observed" rule).

For `UnanimityStrategy`, absence is deliberately not a negative assertion: treating an offline input
as `False` would manufacture dissent (for example, an unavailable door contact would claim that a
door is open). `min_available` is mandatory precisely so a configuration must state how much partial
availability it accepts; `min_available=len(inputs)` makes every configured input required, while a
smaller value retains the same exclusion semantics but opts into degraded operation explicitly.

`FormulaStrategy` is the deliberate exception: §5.3 passes the full ordered input sequence to the
formula so it can make a formula-specific distinction between negative evidence and missing evidence.
Its generic availability gate is `min_inputs`, counted only over available facts; it never receives
fresh data or bypasses the formula-result confidence validation. A formula must not treat an
unavailable input's `value` or `confidence` as meaningful, and an inherited-confidence result may
select only an available input. This exception is narrow and does not change the exclusion semantics
of the four closed generic strategies.

For the two boolean vote strategies, this exclusion applies **only** to inputs already marked
`available=False`. An input marked available but carrying a non-boolean value is not another form of
unavailability; it follows the Boolean vote contract in §5.1 and invalidates that fusion result for
the cycle with a diagnostic.

**Excluding unavailable inputs can leave *something* to combine while still leaving too little to
trust — a distinct problem from the empty-population case, with its own gate, not folded into
`confidence`.** If 4 of a `WeightedQuorumStrategy`'s 5 configured sensors go `available=False`
simultaneously (a Zigbee segment losing power, say), the remaining one sensor's vote is not "empty" —
`categorical_confidence` would happily compute a confident-looking ratio from it alone, even though
almost nothing was actually observed. This is exactly the distinction Layer 1 §4.2 already draws for
`min_support` — "enough data to trust this at all" is a separate boolean gate from "how much the data
agrees" — applied here to input *completeness* rather than sample count: `min_available_weight`
(`WeightedQuorumStrategy`) and `min_available` (`UnanimityStrategy`), both declared alongside their
strategy (§5.1). Below the floor, the derived `HouseFact` is `available=False` — same outcome as the
fully-empty case, same reason, just a less extreme trigger — never a technically-correct but
misleadingly confident number computed from a handful of survivors. This is deliberately a **local**
gate, per `FusionRule`, not a duplicate of Recovery's system-wide `degraded_recovery` classification
(Layer 0 §7.1): Recovery's classification is about the overall runtime, and would not necessarily
fire when only this one `FusionRule`'s specific inputs are affected while the rest of the house's
entities are fine — the two operate at different granularities and are not meant to substitute for
each other.

### 5.6 A `FusionRule` may consume another `FusionRule`'s output

**Resolved 2026-09-04, developer-requested performance review.** `FactRef` (§5) addresses an input by
`fact_type`/`Location`, never by producer id — so nothing in `FusionRule` itself distinguishes "this
input came from a `Sensor`" from "this input came from another `FusionRule`". A `FusionRule` may
freely list, in `inputs`, a `FactRef` that another `FusionRule`'s own `produces`/`where` matches.
Concrete motivating case: "zone occupancy" reusing "room occupancy" (itself already a
`physical_evidence.weighted_evidence` `FusionRule`) instead of re-deriving from every room's raw sensors again,
duplicating weights/threshold/stability across every consumer that wants a coarser view.

**Why this is safe for the "decide and act fast" goal, not a regression from the earlier "two waves
only" position.** `FusionRule`s are fixed per staged composed generation (§2.5) — the dependency
graph between `FusionRule`s is therefore **static and fully known before the engine runs a cycle of
that generation**, not
something that changes at runtime. This means the two expensive-sounding operations — detecting a
cycle (a `FusionRule` must never depend on itself, directly or transitively) and computing an
evaluation order — happen **once, at registration/startup**, via a standard topological sort over the
`FusionRule` dependency graph (an edge from A to B when A's `produces`/`where` matches one of B's
`inputs` — well-defined only because §2.3 guarantees exactly one producer per `(fact_type,
Location)`, so this edge is never ambiguous). Only `FactRef`s with `previous_cycle=False` (§5, the
default) contribute an edge to this graph. A validated FormulaStrategy self-memory reference is
excluded because it reads an immutable prior value, not a current-cycle producer; every other
`previous_cycle=True` reference is rejected during staging (§5.8). A registration that
would introduce a cycle among the remaining, current-cycle edges is rejected at startup, loudly,
never silently accepted. Per-cycle, the engine simply evaluates `FusionRule`s in that precomputed order — one wave
per level of real chaining, not a fixed two. The actual latency cost is therefore proportional to how
deep the *real* dependency graph gets, which stays small under core-team curation (nobody is
registering 50 levels of derived aggregates) — the earlier "cap at two waves" position was protecting
against a cost that a registration-time topological sort already avoids paying per cycle.

**The real performance risk from chaining is not compute time — it's `stability` (§5.2) stacking, and
it deserves to be understood precisely, not just flagged.** Each additional level of chaining is
still pure, synchronous computation (§2.2) — microseconds, not a measurable latency concern on its
own. The actual risk is that **debounce windows accumulate across levels, silently, for whoever
configures a higher tier without knowing what a lower tier already waited.** Worked through with
concrete numbers:

- Tier 1 — `physical_room_occupancy` (the core-generated `FusionRule` of §2.6.1,
  `physical_evidence.weighted_evidence` over the room's evidence Sensors,
  producing `occupancy.physical`):
  `Stability(to_true=None, to_false=Window(seconds=120))`. Occupied is reported instantly; vacant is
  reported only after the room has read empty for 120s.
- Tier 2 — `physical_zone_occupancy` (`FusionRule`, `inputs` = several rooms'
  `physical_room_occupancy` `FactRef`s,
  `WeightedQuorumStrategy(weight=1` for each, `threshold=1.0)` — "any room occupied," §5.1's
  redundancy-with-`UnanimityStrategy` note): if configured with its *own*
  `Stability(to_true=None, to_false=Window(seconds=60))`, the intent is "wait 60s before calling the
  zone vacant." But tier 2 is watching tier 1's **already-debounced** output, not the raw sensors — so
  the zone doesn't actually go vacant until `physical_room_occupancy` itself commits vacant (120s after the
  room emptied) *plus* tier 2's own 60s dwell on top of that. **Total: 180s, not 60s** — a number
  nobody configuring either tier in isolation would arrive at by reading either one's own definition.
- The instant-on side does **not** compound the same way: if every tier uses `to_true=None`, an
  "occupied"/"true" transition stays instant no matter how many levels are chained, since a `None`
  window never waits regardless of what fed it. The stacking risk is specific to the debounced
  direction — good news for exactly the kind of case (a light that must react immediately) that
  motivated `Stability` in the first place, but no reason to treat the debounced side as low-stakes:
  an unexpectedly slow "vacant"/"off" propagation is still a real, user-visible correctness problem
  (e.g. security arming logic waiting 3 minutes longer than anyone intended to treat a zone as clear).

**Resolved as staged visibility, not a structural restriction.** Stability remains legal at every
semantic level. During `RegistryGeneration` staging, after the same-cycle Fusion DAG is topologically
resolved, Layer 2 computes a `StabilityPathSummary` for every `FusionRule`: the maximum cumulative
delay and one deterministic input path that realizes it, separately for the two transition directions.

```python
@dataclass(frozen=True)
class StabilityPathSummary:
    to_true_delay: Window | None
    to_true_path: tuple[str, ...]    # upstream fusion_ids, then this fusion_id
    to_false_delay: Window | None
    to_false_path: tuple[str, ...]
```

For a plain symmetric `Window(seconds=s)`, both directions add `s`; for `Stability`, `to_true=None`
or `to_false=None` adds zero in its respective direction. A summary delay of `None` means exactly
zero elapsed time; every positive summary delay is a `Window`. The summary adds the rule's own delay to the
largest matching-direction summary of any current-cycle upstream Fusion input; a Sensor input starts
at zero. A `previous_cycle=True` input is not a same-cycle propagation path and contributes no delay.
Tied paths are selected by stable `fusion_id` order, making the diagnostic reproducible.

The summary is immutable active-generation metadata, exposed to diagnostics and the future panel. It
does not alter candidate evaluation, arm a job, enter a semantic fingerprint, or impose a warning
threshold. Thus a room-level 120-second false dwell followed by a zone-level 60-second false dwell
reports `to_false_delay=Window(seconds=180)` and the responsible chain, while both independent debounces remain valid.
This makes end-to-end latency reviewable without inventing an arbitrary limit or forbidding a useful
semantic separation.

### 5.7 Source location vs. destination location

**Resolved 2026-09-05.** Every `FactRef` in `inputs` carries its own **source location**
(`FactRef.where` — where that specific input was observed); `FusionRule.where` is the derived fact's
own **destination location** (what the derived fact is *about*). Nothing related these to each other
until now. The right relationship turns out to differ by how a strategy actually uses its inputs, not
to be one blanket rule — worked out per strategy:

- **`DirectStrategy`**: exactly one input — a registration-time arity check (previously only implied
  by the word "one" in prose, never actually verified). The destination always equals that one
  input's source location; `DirectStrategy` relabels `fact_type` only, never `where` (§5.1's dataclass
  comment previously said it could relabel "a new fact_type/Location" — corrected: no concrete use
  case exists for changing location while passing a value through unchanged, and allowing it would
  quietly defeat the point of stating an invariant here at all). `FusionRule.where` is still a
  mandatory field regardless of strategy — for `DirectStrategy` specifically, a configured `where`
  that doesn't match the single input's `Location` is rejected at registration time (clarified
  2026-09-08), the same discipline as every other registration-time invariant in this document, not a
  value silently overridden by the derived one.
- **`UnanimityStrategy`/`WeightedQuorumStrategy`/`FormulaStrategy`**: these three combine *all* their
  inputs simultaneously, in the same cycle, into one value — by construction, the result is about the
  combined scope of every source, never something finer than any one of them. The destination must
  equal, or be coarser than, the smallest `Location` containing every input's source location (the
  "join") — a coverage check, not a simple membership check, since a source can itself be `zone`- or
  `rooms`-scoped, not only `room`-scoped: every room covered by every source location must also be
  covered by the destination location. Concretely: a `casa` destination is always valid, regardless of
  input locations, since `casa` covers every room; a `zone` destination is valid only if every room
  covered by every source (a source `room`'s single room; every room in a source `zone`'s `room_ids`,
  Layer 1 §6; every room in a source `rooms` set) is a member of the destination `Zone`'s own
  `room_ids`; a `room`/`rooms` destination is valid only if every room covered by every source is
  already exactly that room or a member of that destination's room set. Checked at registration time,
  in the same pass that already walks every `FusionRule`'s `inputs` for §2.3's producer-uniqueness
  check and §5.6's cycle detection — no new traversal needed.
  **Formula-declared destination (CA5).** A registered formula whose result describes one specific
  input's place rather than the combined scope may instead declare an exact destination rule in its
  `validate_binding`; that rule replaces the join check for that formula only and is part of its
  implementation version. `numeric.difference.v1` places its result at the minuend's Location;
  `environment.solar_incidence.v1` at the subject opening's owner room;
  `environment.humidity_ratio.v1` at the temperature and relative-humidity inputs' Location (a
  casa pressure input does not widen it); `numeric.hysteresis_condition.v1` at its numeric input's
  Location. A formula without a declared rule keeps the join check, and no administrator can supply
  or override one.
- **`PrecedenceStrategy`**: deliberately exempt from any such rule. A fallback chain's whole point can
  be "use a coarser or differently-scoped reading as an approximation when nothing more specific
  exists" — e.g. a bedroom's own TRV temperature sensor, falling back to a whole-house outdoor
  reading (`where=Location(scope="casa")`) when the room sensor is unavailable, with the `FusionRule`
  itself declaring `where=Location(room="bedroom")` throughout, regardless of which input actually
  won. A join-based rule here would reject exactly this legitimate, intentional case — this is not an
  oversight, it is the one strategy where source and destination location are allowed to diverge
  freely, by design.

A `previous_cycle=True` self-reference (§5.8) trivially satisfies whichever rule above applies: its
source location *is* the `FusionRule`'s own destination location, by construction (same `fact_type`,
same `where`), so the join is always exactly met, never coarser or narrower.

### 5.8 Temporal self-memory in `FormulaStrategy`

**Resolved 2026-09-12: one explicit form of temporal recursion only.** A
`FactRef.previous_cycle=True` is accepted only as a self-reference inside a `FormulaStrategy`: its
`fact_type` and `where` must exactly equal the owning `FusionRule.produces`/`where`, and the resolved
core formula's `validate_binding` must expressly permit the input's position and count. It resolves
from Layer 0's sealed `PreviousCycleSnapshot` as of the **previous completed** cycle. The snapshot is
pre-hydrated before the DAG only after a clean restart; no `FusionRule` reads disk while evaluating.

This preserves the useful explicit-memory case while rejecting `A(t) <- B(t-1)` and mutual temporal
networks such as `A(t) <- B(t-1)`, `B(t) <- A(t-1)`. Those networks have no same-cycle topological
cycle, but create state machines with opaque initialization and evolution. A demonstrated future need
for delayed reads of another producer requires a separately specified temporal contract; it is not an
implicit capability of every FusionRule.

**Why self-reference is safe here specifically, when §5.6 forbids it in general.** A `FusionRule`
depending on its own *current*-cycle output has no well-defined evaluation order — that is a genuine
cycle, correctly rejected by §5.6's topological sort. A `FusionRule` depending on its own *previous*
cycle's output has no such problem: that value is already fixed, computed, and immutable by the time
the current cycle begins evaluating anything. It is memory, not a dependency requiring an ordering
decision — which is exactly why this validated self-memory input is excluded from §5.6's dependency
graph entirely (it never needs to be topologically ordered relative to anything).

**What this enables: stateful/recursive computation inside `RegisteredFormula.compute`, without
breaking its pure, stateless signature (§2.2).** A `FusionRule(strategy=FormulaStrategy(...))` can list,
among its `inputs`, a `FactRef(fact_type=<its own produces>, where=<its own where>,
previous_cycle=True)`. `compute` receives this exactly like any other input — one fixed-position
`HouseFact` in its complete `Sequence[HouseFact]`, possibly marked unavailable — so `compute` itself
stays a pure function of its given inputs; the
"memory" is made explicit as ordinary data sourced from Persistence (Layer 0 §4), never a hidden side
channel or module-level mutable state. This is what makes a genuinely recursive/temporal computation
expressible with the existing, closed, core-team-reviewed `FormulaStrategy` mechanism — no sixth
strategy needed:

- **A recursive Bayesian filter** (updating a posterior probability cycle over cycle, using last
  cycle's posterior as this cycle's prior) — the motivating case for this section. `compute` reads
  this cycle's raw sensor evidence plus its own previous posterior, returns the updated posterior as
  `value` and a dispersion derived from how far that posterior sits from certainty (0 or 1). It is a
  `confidence_mode="continuous"` formula, feeding `continuous_confidence` (§5.4) through the declared
  contract rather than through a special case.
- **An exponential moving average or a running accumulator** — the same shape: this cycle's raw input
  plus the previous cycle's own accumulated value, combined by whatever formula `compute` implements.

**Startup and failure.** On the very first cycle a `FusionRule` ever runs — no previous cycle exists
yet — a `previous_cycle=True` `FactRef` resolves `available=False` (Layer 0's general "starts clean"
default). It remains in its configured position as `available=False`: if the other available inputs
meet `min_inputs`, the formula is called and can explicitly choose an initialization path; otherwise
the derived fact is `available=False` without calling `compute`. The same conservative availability
applies to the first cycle after an unclean restart, missing/mismatched clean-shutdown marker, or
durable-batch failure not followed by a successful batch: an older durable record is never
misrepresented as the immediately preceding cycle. After a clean restart, Layer 0 pre-hydrates the
declared keys from the matching durable cycle
before evaluation, so recursion continues without a formula-side I/O read. In a running process, even
a durable-batch failure leaves the sealed in-memory snapshot available to the next cycle; after one
new completed cycle, it again supplies the prior value normally.

---

## 6. `Actuator`

`Actuator`'s existing principle — inventory fact only, never a command — is unchanged:

```python
@dataclass(frozen=True)
class ActuatorChannel:
    controlled_channel: str            # stable canonical id, unique within its Actuator
    channel_kind: str                  # one closed core semantic channel kind
    observable_state_contract_id: str  # closed core contract for valid physical control edges
    actuation_adapter_id: str          # closed core adapter binding; never an HA service/feature snapshot
    hold_scope: Literal["channel", "changed_facets"] = "channel"
                                          # optional administrator choice; only staged when the
                                          # versioned adapter proves complete affected-facet sets

@dataclass(frozen=True)
class Actuator:
    actuator_id: str
    entity_id: str
    where: Location
    opening_id: str | None = None       # which physical opening this actuator operates, when
                                          # applicable (a shutter) — a mechanical sub-detail of a
                                          # room-scoped actuator, not a WHERE tier of its own
    is_external: bool | None = None     # the actuated element is designed for exterior use and faces
                                          # the outside (IFC `IsExternal` semantics); None = undeclared.
                                          # Administrator-declared physical property; see "Exterior
                                          # exposure" below
    display_name: str | None = None     # presentation name (§2.7); None: the HA entity's current name
    actuator_role: str | None = None    # coarse role, e.g. "light", "shutter", "hvac_unit",
                                          # "water_valve", "switch" (a generic on/off outlet whose
                                          # controlled load Heima doesn't otherwise know). Resolved
                                          # 2026-09-06: deliberately a plain str, not a closed enum —
                                          # same reasoning, and the same words, as Layer 1 §3's
                                          # fact_type: "a closed vocabulary here would fight" routine
                                          # growth. Home Assistant itself has no closed vocabulary of
                                          # device domains/classes — it adds new ones continuously —
                                          # so closing this here would mean a new HA device class
                                          # cannot be represented until a core-team code release,
                                          # exactly the risk the naming convention exists to avoid.
                                          # Role is a coarse, non-exhaustive hint for Layer-8
                                          # candidate suggestions and sibling-role discovery
                                          # (below) — not a runtime capability or admission model.
                                          # A Reaction binds staged channel contracts, never a
                                          # role-string lookup. HA's own richer
                                          # per-entity data (domain, device_class, supported
                                          # features) remains authoritative only at the application
                                          # boundary; it is never duplicated into this field or used
                                          # as an unstaged Reaction admission vocabulary.
    channels: tuple[ActuatorChannel, ...] = ()
                                          # zero or more registered logical control dimensions. An
                                          # unsupported/observation-only HA endpoint remains a valid
                                          # Actuator with no Heima-actuable channel.
    device_id: str | None = None        # same HA device_registry reference as Sensor.device_id
                                          # (§3), for panel grouping + sibling-role discovery
    hold_duration: Window | None = None   # one positive administrator setting shared by all
                                          # fixed-duration channels of this Actuator; omitted
                                          # when every channel uses next-step release
    power_recovery_policy: Literal["reconcile", "never", "require_confirmation"] = "never"
                                          # resolved 2026-09-09: per-actuator policy for Layer 0 §7.4's
                                          # baseline-plus-current-evaluation recovery. "reconcile"
                                          # permits automatic application of the final current target;
                                          # "require_confirmation" proposes it; "never" records no
                                          # recovery target and never applies one automatically. This
                                          # policy is handed to the ApplyStep-owning layer during
                                          # composition, which records coalesced per-channel Layer-0 snapshots on
                                          # accepted target changes; Layer 0 never queries this live
                                          # registry at recovery time.
```

#### Exterior exposure

An Actuator's position is its `where` room and, where applicable, its `opening_id`; Topology (Layer 1
§7) tells whether that room is `exterior` and whether that opening faces an exterior side. Position
alone cannot tell whether
the actuated element itself is mounted outside: an interior blind and an exterior awning can serve
the same exterior window. `is_external` records that physical property once per device, following
IFC's `IsExternal` property of `Pset_ShadingDeviceCommon`/`Pset_WindowCommon`. Staging rejects
`is_external=True` for an Actuator in an `interior` room whose `opening_id` does not face an exterior
side (Layer 1 §7, `opening_faces_exterior`).

The derived, read-only `weather_exposed` property is `True` when `is_external` is `True`; when the
Actuator's `where` room is `exterior`; or when `is_external` is `None` and its `opening_id` faces an
exterior side (conservative default). Otherwise it is `False`. It is computed at staging from the Actuator and the current Topology, enters
the composed configuration generation (Layer 0 §4.7) and is never re-derived in the cycle. A
descriptor may use it only to derive a staged action variant (Layer 5 §3.2). A terrace or garden is a
registered room with `enclosure="exterior"`.

### 6.1 Registered logical channels

An `Actuator` owns one HA command endpoint; an `ActuatorChannel` identifies one logical, observable
control dimension of that endpoint. `controlled_channel` is stable across cycles and unique within the
owning `actuator_id`; it is the identity used by Layer 0 manual-control evidence, Layer 3 candidate
membership, and Layer 5 correction attribution. It is neither an HA entity attribute name nor a free
policy label. Staging rejects duplicate channel ids, an unknown `channel_kind`, state contract, or
adapter id, and any channel whose core contracts cannot bind to the Actuator's registered endpoint.

`channel_kind`, `observable_state_contract_id`, and `actuation_adapter_id` name closed core-owned
registries. Their vocabulary is deliberately smaller than Home Assistant's device-domain and supported-
feature universe: it represents only control dimensions Heima can observe, reason about, and address
safely. A new or otherwise valid HA endpoint therefore does not require a new core release merely to
be represented as an `Actuator`; it gains a registered channel only when a reviewed core contract
exists for it.

The observable-state contract defines the valid physical state and edge shapes for that channel. At
composition it supplies Layer 0 the frozen ingress binding used to recognize a manual control edge;
Layer 0 never performs a live Layer-2 lookup or infers a channel from an arbitrary HA attribute. The
adapter binding identifies a core translation family available to Layer 5. It does not store an HA
service name, service parameters, or a copy of supported features, and this Layer does not issue a
command.

The same staged binding declares its finite canonical facet set, each facet's
nonempty `[a-z][a-z0-9_]*` key (at most 64 UTF-8 bytes), and an enforceable
maximum canonical JSON byte length for each normalized facet value. Registry
identities that enter these projections likewise have enforceable maximum
RFC-8785 escaped JSON byte lengths, including any Unicode escaping. Layer 5
uses those declared bounds for the lossless scalar audit/follow-up projection;
Layer 0 §6.1 uses them with bounded identities to prove that every possible
complete channel hold-audit fact remains within Layer 1's depth-two and
8 KiB limits. Staging rejects a binding with an unprovable bound, a colliding
facet key, or a combination whose worst case fails that proof. This is a
storage-shape admission rule for Heima's own projections, not an HA feature
catalog or a restriction on the endpoint's unrelated attributes.
The same proof covers Layer 0 §5.1.1.1's one change-only
`ChannelStateValue` per channel: the adapter must produce a complete valid
canonical facet snapshot and exact changed-facet set for every physical
edge, with each facet encoded as bounded canonical JSON text. If the
complete state cannot fit Layer 1's depth-two/8 KiB limit, staging rejects
that channel contract before action or learning uses it. The resulting
fact type is unique per `(actuator_id, controlled_channel)`; no
administrator-supplied fact name or HA attribute becomes its identity.

Layer 5 selects a closed semantic action intent from its Reaction descriptor, then admits an Actuator member only
when that descriptor permits the member's registered `channel_kind` and adapter binding. The subsequent
intent-to-`ApplyStep` translation is Layer-5 behavior; Home Assistant remains the sole authority for
the concrete service schema and whether the current endpoint supports the resulting operation at
application time. Thus channels are a bounded Heima semantic admission contract, not a duplicate HA
capability catalog.

**Initial core channel catalog (CA4-168, CA4-197).** The closed registries above contain exactly two
rows in Initial V3:

| `channel_kind` | `observable_state_contract_id` | `actuation_adapter_id` | HA endpoint | Facets | Suggestion match |
|---|---|---|---|---|---|
| `light` | `light_state_v1` | `ha_light_v1` | entity domain `light` | `power: bool` | `auto` |
| `light` | `light_state_v1` | `ha_switch_v1` | entity domain `switch` | `power: bool` | `review_required`: the administrator declares that the switch controls a light |

Both rows share `light_state_v1`; they differ only in the HA endpoint and the adapter. HA's domain
`switch` does not say what the switch powers, so channel kind `light` on a switch records the
administrator's declaration, and the light/outlet distinction of CA4-168 stays explicit. A switch
that powers anything else stages as an `Actuator` with zero channels.

A catalog row is identified by its `actuation_adapter_id`: the core catalog has at most one row per
adapter, and building it with two rows for one adapter fails bootstrap. The purpose template id
(Layer 8 §6.6), the `actuator_entity` suggestion key (Layer 8 §6.5) and the form's row choice use
this identity (CA4-212). An adapter that needs several rows changes this identity in all three
places through its own issue.

`light_state_v1` maps the HA state `on` to `power=True` and `off` to `power=False`; `unavailable` and
`unknown` are an observation break (Layer 0 §5.1.1.1), never `power=False`; any other state rejects
the observation. A control edge is a change of `power` between two available observations. The
facet's maximum canonical JSON length is 5 bytes. Only `hold_scope="channel"` stages. Brightness,
colour and transition facets are not part of this row: adding a facet is a new contract and adapter
version, never an in-place change of `light_state_v1`. An endpoint with no matching row (cover,
valve, climate…) stages as an `Actuator` with zero channels: it is inventory, has no
channel-state stream and cannot be a Reaction member.

**Actuator suggestions (CA4-197).** Each catalog row declares its HA endpoint predicate and its
suggestion match. An HA entity that matches a row with an `auto` match, is no `Actuator`'s `entity_id`, is no
group entity (below) and is eligible (enabled, not
hidden, no entity category; Layer 8 §6.5, CA4-218) yields one Actuator suggestion (Layer 8 §6.5); an entity that already backs a Sensor still yields one (§6.1,
command ownership is separate from observation). The suggestion prefills an ordinary `Actuator`:
`where` is the Room linked to the entity's HA area, or else to its device's area; `actuator_id` is
`<room_id>_<channel_kind>`, with the suffix `_2`, `_3`, ... when that id is taken; `channels` holds
the row's channel with `controlled_channel` equal to `channel_kind`; `actuator_role` is the
`channel_kind`; `device_id` is the entity's device; `power_recovery_policy` keeps its default;
`hold_duration` is prefilled from `ActuatorDefaults.hold_duration` (CA4-239) and stays editable. The
Room is an administrator decision,
as is `opening_id` for a row whose endpoint operates an opening. An `auto` match prefills the
channel. A `review_required` row yields no entity suggestion (CA4-220): HA's domain does not say
what the endpoint powers, so it is offered only as its purpose template, which asks the row's
question; the answer "no" keeps the form as a zero-channel `Actuator`. An entity that
matches no row yields no Actuator suggestion. A new row adds its own predicate and match with no
Layer 8 change. Each row is also a purpose template of the Actuator form (Layer 8 §6.6, CA4-198).

**Group entities (CA4-220).** An HA entity is a group entity when its state carries the attribute
`entity_id` holding a list of entity ids (HA's group convention, used by the core `group` platform
and by integrations such as Hue for their room groups) or the capability attribute
`group_entities`; its members are the entity ids listed. HA keeps membership as live state, so
Heima reads it only on the slow configuration path and never in staging. A group entity yields no
entity suggestion of any kind: its members yield their own. A `sensor` or `binary_sensor` group (or
`min_max`) is a value HA computes, like the helpers of §3.4, and a group of evidence Sensors
registered beside its members would count the same evidence twice. It remains a legal `Actuator` endpoint chosen
through a purpose template (Layer 0 §5: a light group may itself be the Actuator); when a group
entity and one of its members both back Actuators, both command the same physical endpoints, and
the Actuator form states that overlap (Layer 8 §6.6).

Two concrete changes from today's model, both already decided, restated here for completeness:
`light` is added as a role in active use (today lights bypass the registry entirely, duplicated as
raw `entity_id`s inside every reaction's `entity_steps`); `room_id` collapses into `where: Location`
for the same reason `Sensor` uses it — one shared WHERE representation instead of each registry
inventing its own room-reference shape. **`opening_id` does not** — corrected 2026-09-08, found in
review: this sentence previously claimed both collapsed, contradicting the field's own comment above
("not a WHERE tier of its own") and the dataclass, which still carries `opening_id` as its own
field — `Location` has no "opening" tier to fold it into (§5 of the Layer 1 spec: `casa`/`room`/
`zone`/`rooms`, nothing finer-grained than a room), so `opening_id` correctly stays a mechanical
sub-detail alongside `where`, not inside it. It is optional: a room light, HVAC unit, switch, valve,
or any other actuator that is not mechanically attached to an opening leaves it unset. When set, the
candidate topology's owning room must be exactly the actuator's room location (§2.4); this catches a
miswired shutter without inventing a false opening relation for ordinary room equipment.

One HA command endpoint has one `Actuator` record (§2.4). This is a command-ownership invariant, not
a restriction on observation: the same `entity_id` can still back Sensor registrations, and one
physical `device_id` can expose several separately commanded entities. It makes divergence detection,
channel divergence detection, accepted target ownership, and recovery checkpointing unambiguous.

Commands live only in whichever Reaction (Layer 5) decides to send them — `Actuator` never issues
one itself, and nothing in Layer 2 reads or writes actuator state beyond this inventory record.

**One `ApplyStep`, one owned endpoint and channel target.** The future Layer-5 `ApplyStep` envelope
references exactly one `actuator_id`, one registered `controlled_channel`, and one typed semantic target.
It may compile to a finite ordered sequence of one-service `ApplyCall`s when an endpoint requires
separate HA services to express one logical state, such as HVAC mode, setpoint, fan speed and swing
mode. Each call contains no caller-selectable `entity_id`, `device_id`, area, label, or other HA target
selector. At execution, the runtime resolves the current Actuator record and constructs the sole HA
target from its `entity_id`; it rejects a call that tries to supply or override a target selector. A
Reaction that needs four independent endpoint/channel targets emits four ordered `ApplyStep`s; a bounded
call sequence is never a multi-target command hidden in one payload.

This is endpoint ownership plus bounded semantic-channel admission, not a Heima capability catalog.
The service name, parameter schema, and whether the current HA entity supports that operation remain
Home Assistant's source of truth and are validated by HA when the step is applied. Heima neither
persists a duplicate supported-feature model nor reimplements service validation. The initial Layer-5
execution contract preserves the Reaction's declared step order; any future concurrency must be an
explicit Layer-5 scheduling policy and cannot weaken the one-endpoint-per-step or per-step provenance
rule.

Descriptor-specific target schemas are defined at their Layer-5 owner, not in this device-agnostic
registry. Layer 2 stages only the registered channel kind, observable-state contract, adapter and
bounded facet vocabulary; Layer 5 checks the target contract against that binding (§6.1 and Layer 5
§6/§7). The adapter's translation row remains responsible for the actual HA service call(s), and HA
remains authoritative for current endpoint support.

`hold_scope="channel"` is the default and needs no administrator input. `changed_facets` is an
optional administrator choice on an individual registered channel, exposed only when the versioned
core adapter can identify every facet affected by every admitted HA call, including predictable
side effects. The administrator never enumerates actions or facet dependencies. If the mapping is
unknown or incomplete, staging refuses the selective scope and uses channel scope; it never
assumes that on/off, position, mode, or intensity has a universal hierarchy.

`hold_duration` is required and positive when any channel of this Actuator is staged for a
fixed-duration Reaction. That one Actuator setting applies to every fixed-duration channel; it
does not cause holds on distinct channels to share an activation time or deadline. The Actuator
may omit it only when none of its channels uses fixed-duration release. The core descriptor, not
an observation source or resident, declares fixed-duration versus next-Reaction-step release.

**House default hold duration (CA4-239).** One `ActuatorDefaults` is staged with the registry
generation (§2.5) by an administrator, like `GuestStayDefaults`:

```python
@dataclass(frozen=True)
class ActuatorDefaults:
    hold_duration: Window = Window(1800)   # prefill of new Actuators; positive
```

It is read only when an Actuator suggestion or template is prefilled. It is not a fallback: an
Actuator without `hold_duration` stays without it, and changing the default changes no existing
Actuator. The generation without an authored value uses 30 minutes.
Staging rejects a next-step mode whose versioned descriptor cannot supply a stable timed step identity and target
change for the same Reaction/channel (Layer 5 §6.0). There is no implicit fallback from
next-step release to `hold_duration`. Holds never survive restart (Layer 0 §6.3).

`power_recovery_policy` similarly does not create a live Layer-0-to-Layer-2 dependency. At
composition, the policy is supplied to the layer that owns accepted actuator targets; that owner
uses Layer 0 §7.4's checkpoint service only for `"reconcile"`/`"require_confirmation"` targets.
Layer 0 later exposes an opaque recovery baseline; it neither looks up an `Actuator` nor issues a
command itself.

---

## 7. Relationship to Layer 0 and Layer 1

- **`HouseFact`/`Provenance` shape**: every `Sensor` and `FusionRule` produces plain `HouseFact`s per
  Layer 1's contract — Layer 2 adds no new envelope, no parallel representation.
- **Confidence functions**: called, never reimplemented (§5.4) — Layer 2's only job is picking which
  Layer-1-owned function applies and supplying its inputs, per the split Layer 1 §4.2 establishes.
  `Sensor.reliability` (§3.2) is the same split applied to raw readings: not a new function, Layer 1
  §4.2 already permits a raw `Sensor` to report other than `1.0` "with a concrete evidentiary
  reason" — Layer 2 is simply where that allowance becomes an actual, declared, reviewable value
  instead of unexercised prose.
- **Storage/timing**: every produced `HouseFact` goes through Layer 0's Persistence and Timing
  exactly as any other fact. `FusionRule.stability` (§5.2) is the one Layer-2-specific addition on
  top: `Window`/`Stability` themselves are comparison values (`Stability` composed of three
  `Window` fields: `to_true`, `to_false`, `unavailable_grace`), reusing Layer 0's own elapsed-time discipline (§3.2) for the actual check — but the
  pending-transition *tracking* that debounce requires (which candidate is pending, since when) is
  new here, not something Layer 0's `Window` type provides on its own. Exactly the dwell fields
  `Stability.to_true`/`to_false` accept a `LearnedWindow` in their place, per Layer 0 §3.2's
  substitution rule. Its calibrated value is selected through the Layer-2 serving adoption chain
  (Layer 3 §4.9, CA4-222) and clamped into `[minimum, maximum]`; without an eligible adopted
  revision the dwell uses `seed`. `Stability.unavailable_grace`, `Sensor.max_source_age` and
  `Actuator.hold_duration` are explicit declared policies or promises and accept only a fixed
  `Window`.
- **`FactSource`**: a `Sensor`-produced fact carries `kind="sensor"` — a direct single-binding read.
  A `FusionRule`-produced fact carries `kind="analyzer"`, per Layer 0 §5's now-precise definition
  ("derived from combining or analyzing existing data rather than one direct entity read" —
  `FusionRule` qualifies by that property regardless of being same-cycle and deterministic, not by
  being statistical; this was genuinely ambiguous before Layer 0 §5 got per-value definitions,
  resolved 2026-09-03, `v3_backlog.md`). `source_id` is the `sensor_id`/`fusion_id`, unchanged by a
  `FusionRule` chaining onto another `FusionRule`'s output (§5.6) — that's still just a fact read by
  `fact_type`/`Location` like any other input.
  The fusion also sets Layer-0 `FactSource.route_fingerprint` to a SHA-256
  digest of RFC-8785 canonical JSON over its stable evaluated input route.
  `DirectStrategy` and `PrecedenceStrategy` include the one selected `FactRef`
  and that fact's `FactSourceFingerprint`; `UnanimityStrategy` and
  `WeightedQuorumStrategy` include the canonically ordered considered input
  refs and their source fingerprints. A `FormulaStrategy` includes its
  canonically ordered available input refs and source fingerprints; the
  formula registry may further narrow that list only through a versioned
  declared selection rule. The route excludes input values, confidences,
  timestamps, correlation ids and evidence; those first two are separately
  compared by `FactChangeFingerprint` or affect the output calculation.
  An unavailable or newly selected input therefore changes the route only
  when it changes the evaluated set. The finite registered input list bounds
  this calculation, and the Fusion DAG prevents recursive source cycles.
- **Evaluation ordering**: the topological sort that lets a `FusionRule` consume another
  `FusionRule`'s output (§5.6) is Layer 2's own registration-time mechanism, not something Layer 0's
  Timing owns — Layer 0's `AtJob`/`CronEntry` schedule *when* a cycle runs, not the *order* in which
  Layer 2 evaluates its own registrations within one.
- **Divergence Hold Manager**: Layer 5 passes the validated Actuator channel key, observed
  divergent facets, staged scope, release mode and any fixed `hold_duration` after its own
  physical-confirmation checks (Layer 0 §6). Layer 0 never looks up this registry.
- **`FactRef.previous_cycle` (§5.8)**: supplies only the validated FormulaStrategy self-memory case.
  Resolution reads Layer 0's sealed `PreviousCycleSnapshot` (§4), never the live registry, history
  buffer, formula-side durable query, or bespoke Layer-2 cache. Layer 0 pre-hydrates that snapshot
  before the DAG only after a clean restart; first-ever and unclean-restart cycles resolve
  `available=False`.

Layer 2 depends on both Layer 0 and Layer 1. Layer 0 accepts validated channel keys,
release contracts and configuration deltas supplied at composition; it never queries the Layer 2
registry at runtime.

---

## 8. Not yet decided

Open cross-layer contracts are tracked in the CA4 backlog. No open CA4 item is currently owned by
this layer.

---

## 9. Acceptance criteria (for the eventual implementation phase)

- Two south windows in one room without explicit names are rejected at staging because their
  composed names collide; naming one of them applies. The same composed name in two rooms is valid.
  A 65-character explicit name, or two Reactions or Zones whose names differ only by case or
  trailing space, are rejected. A Sensor or Actuator without a name shows its HA entity's current
  name, and renaming that entity in HA changes no fingerprint and needs no commit (§2.7).
- A `Room` with a linked HA area and no `display_name` shows the area's current name; renaming the
  area in HA changes the shown name and no fingerprint. Moving the area to another HA floor
  changes nothing in Heima until an administrator edits `floor` and commits. A duplicate
  `ha_area_id`, an unknown area or a room with neither area nor name is rejected at staging
  (§2.6).
- `Person` (§2.8, CA4-118): a `Person(resident)` linked to an HA user makes that user's actor
  `household_role="resident"`; an HA person left unclassified, and an HA user no `Person` links to,
  count for nothing (`household_role="none"`). Relinking the HA person to another user in HA changes
  no authority and raises a drift diagnostic until an administrator commits. A duplicate
  `ha_person_id` or `ha_user_id`, or an unknown HA person or user, is rejected at staging.
  Reclassifying or removing a `resident` who is still in `HouseholdConsentAuthority` is rejected at
  staging; after the authority removal with its dispositions (Layer 5 §7.1.1, CA4-136) the same
  edit validates.
- Casa occupancy and household presence (§2.8.1, CA4-120): a casa `occupancy.evidence` Sensor
  bound to a `device_tracker.*` or `person.*` entity is rejected; the core-derived
  `occupancy.evidence.person.<id>` is `corroborating` and alone never makes casa occupancy `True`
  without a positive true dwell. No `presence.evidence.*` Sensor exists: the household fusion reads
  the tracked residents' `occupancy.evidence.person.<id>` facts, and a second Sensor on a `person.*`
  path is rejected. With no tracked resident no rule is generated and `presence.household` is
  `available=False` with a diagnostic. With two tracked residents, one `home` gives `presence.household`
  `True`; both `not_home` give `False`; one `not_home` and one `unavailable` give `available=False`
  after `unavailable_grace`. A resident whose HA person has no tracker is excluded with a diagnostic,
  and alone at home yields `presence.household=False` while casa occupancy is `True`. A guest's
  person never feeds `presence.household`.
- Fact value contracts (CA4-153): a temperature Sensor with canonical unit `°C` has a `numeric`
  `°C` contract; `numeric.difference.v1` over two such inputs validates and declares a `numeric`
  `°C` output, and over `°C` and `%` it is rejected at staging; `numeric.hysteresis_condition.v1`
  with `source_unit="W/m²"` over a `°C` input is rejected; its boolean self-memory input receives
  its own declared output contract. A `PrecedenceStrategy` over a `boolean` and a `numeric` input is
  rejected; a Layer-4 slot requiring `categorical(present, absent)` over a `boolean` producer is
  rejected. A mapping `{"on": True}` with `default=False` is `boolean`; `{"playing": "playing"}` with
  `default="idle"` is `categorical(idle, playing)`; `{"on": True, "x": "y"}`, `{"low": 1}` and
  `default=None` are rejected (CA4-154).
- Structured claims (CA4-155): `household.guest_stay` and `household.planned_absence` derive
  `structured` contracts with schemas `household.guest_stay.v1` and `household.planned_absence.v1`.
  A Layer-5 plan input naming `household.planned_absence.v1` validates; one expecting `boolean`, or
  naming `household.guest_stay.v1`, is rejected; a `DirectStrategy`, `PrecedenceStrategy` or Formula
  over either fact is rejected; a Layer-7 slot on either is rejected. A value with an extra or
  missing field fails the producer contract. Restaging an archive whose consumer names a retired
  schema version marks that consumer `breaking`.
- Self-memory order (CA4-156): for `numeric.hysteresis_condition.v1` step 2 declares `boolean` with
  the self position `None`; step 3 receives `(numeric(<unit>), boolean)` and validates; a validator
  cannot return a different output contract; staging never evaluates `compute` or inspects a stored
  value to type the self input. `numeric.difference.v1` declares `numeric(source_unit)` from
  configuration alone. Restaging an archived hysteresis rule yields the same order and contracts.
- Composed names (CA4-163): two north windows in one room are rejected without a `display_name`, in
  `en` and in `it`; a north window in the kitchen and one in the living room do not collide; the
  kitchen renders as "North window · Kitchen" / "Finestra nord · Cucina" from the room's effective
  name; renaming the kitchen's HA area changes the rendered name only, not the collision check or any
  fingerprint; two Reactions of one descriptor on one subject collide; an identical restage gives
  the same result. A Reaction's label resolves from `reaction_descriptor.<id>.label` in `en` and
  `it`; a descriptor without a label in a shipped locale, or two descriptors with the same label in
  one locale, fail the resource test (CA4-164); a core label change that collides with an explicit
  name at restage yields a diagnostic, not an invalidation.
- Formula staging access (CA4-162): the physical-evidence validator reads each input's admission and
  correlation group only from its `StagedFormulaInput`, and the solar validator reads its opening only
  from the `FrozenTopologyView`; neither can query the registry. Changing a source Sensor's
  `physical_evidence_admission` from `corroborating` to `immediate`, its
  `physical_evidence_vacancy`, or its `correlation_group`,
  changes the physical-evidence rule's execution fingerprint and impacts it (force-write,
  `previous_cycle` reset) and its consumers; changing an opening's orientation impacts the solar
  rule. An unrelated Sensor or opening change leaves both fingerprints unchanged. Restaging identical
  configuration yields identical plans and fingerprints.
- Cooking heat sources (CA4-160): a cooktop Sensor and an oven Sensor in one kitchen register
  `appliance.cooking_heat_source_active.<sensor_id>` facts that coexist; a burner aggregate Fusion
  produces `appliance.cooking_heat_source_active.<fusion_id>`; a second producer with the same
  suffixed fact type at that room, the unsuffixed fact type, a non-room `Location` and a non-boolean
  contract are rejected; renaming the HA entity changes no fact type.
- Core household provenance (CA4-165): a guest stay active from a calendar window and then also
  from a panel declaration keeps its value and is written once more with a new route fingerprint;
  the fact never carries the declaring person; an inactive or unavailable fact has
  `route_fingerprint=None`; the untracked presence fact has `kind="system"` and the generated rule
  that replaces it `kind="analyzer"`.
- Core producer fingerprints (CA4-158): adding a keyword to the planned-absence source changes its
  fingerprint and lists the Layer-5 planned-absence Reactions as `semantic_only`; changing
  `GuestStayDefaults.guest_room_ids` does the same for `household.guest_stay` consumers; reordering
  the same entities or re-casing a keyword to the same normalized text changes nothing; saving or
  ending a panel declaration changes no fingerprint and produces no impact record. A house with no
  tracked resident has the fixed untracked producer; the first tracked resident's commit lists
  `presence.household` consumers as impacted by a producer replacement. Restaging an archive with
  the same configuration and versions yields identical fingerprints; a core upgrade that bumps a
  version re-classifies dependents at bootstrap (Layer 0 §4.7).
- Empty calendar classifier (CA4-157): `CalendarInterpretation(KeywordClassifier({}, []))` is
  rejected at staging; a classifier with categories `vacation` and `guests` derives
  `categorical(guests, vacation)`. An archived generation holding an empty classifier fails restage,
  invalidates that Sensor and its consumers with a diagnostic through the bootstrap code-upgrade
  path (Layer 0 §4.7), and never yields a permanently unavailable Sensor. Changing a Sensor's canonical unit lists every consumer as `breaking`. No contract is
  computed or read in an evaluation cycle.
- Security and opening state (§2.10, CA4-126): an `alarm_control_panel` bound to
  `security.alarm_mode` with a mapping missing `armed_vacation` is rejected; a `security.lock`
  Sensor without `related_opening_id`, or a second one for the same opening, is rejected; an
  unmapped lock state yields `available=False`. One exterior window contact registered once as
  `opening.open` feeds both `safety.posture_check` and an `external_exchange` learner's
  `observed_opening_state`; a second Sensor on that contact is rejected, and a Layer-3 or Layer-4
  binding of `security.alarm_mode` or `security.lock` is rejected.
- Declared household context (§2.9, CA4-121): a calendar event matching only the guest-stay keywords
  activates `household.guest_stay` with the default guest rooms; a resident's panel declaration
  "guests, room 2" with no end keeps it active until ended; a guest or device-account declaration is
  rejected in the backend. Absence windows 1–7 and 7–10 from two calendars give one active interval
  1–10. A panel absence with a failed calendar read makes `household.planned_absence` unavailable; a
  three-week absence reads `active` with `end_beyond_horizon=true` until its end enters the 14-day
  horizon. One event "on holiday, grandparents at home" activates both facts. An active declaration
  survives a restart. A source with an unknown calendar or an empty keyword list is rejected.
- An Actuator with `is_external=True`, in an `exterior` room, or with `is_external=None` on an
  opening facing an exterior side (including a plain window with default `other_side`) is
  `weather_exposed`; one with `is_external=False` in an `interior` room, or on a window toward an
  `interior` garage, is not. `is_external=True` on an interior opening of an interior room is rejected
  at staging (§6).
- A registered Actuator channel has a unique bounded normalized
  `ChannelStateValue` projection under Layer 0 §5.1.1.1; its full facet
  snapshot and exact changed-facet set fit Layer 1's depth-two/8 KiB value
  bound. Staging rejects a missing observable facet, noncanonical value,
  duplicate channel identity or unprovable size, while unrelated Actuators
  remain registerable (§6.1).
- A staged state/attribute Sensor with `max_source_age` becomes unavailable
  when the HA source timestamp is missing, future-dated or older than its
  positive `Window`; an unchanged but newly reported value uses `last_reported`,
  not `last_updated`, and an expired report opens stream coverage at the known
  expiry instant without backdating the emitted fact. The ordinary `AtJob`
  checks expiry even when no HA edge arrives, and a newer report re-arms
  that one job without creating an extra fact. A numeric Sensor with bounds rejects a converted value
  outside its finite canonical-unit interval. Neither gate reuses its previous
  value or blocks an unrelated Sensor (§3.2–§3.3).
- When solar geometry is required, the two core-generated `sun.sun` attribute
  Sensors alone claim casa `external.solar_elevation` and
  `external.solar_azimuth`. One snapshot yields both in radians through the
  registered degree converter. A duplicate claim, wrong unit/converter,
  impossible angle, missing attribute, stale/unavailable Sun state or changed
  observer location cannot yield an available solar-incidence input; unrelated
  automations continue. A north- and south-facing opening consume the same
  geometry pair through distinct staged formula configurations (§3.6/§5.3).
- A configured HA `schedule.*` helper can feed the casa-scoped
  `quiet_hours.active` state claim through the ordinary `StateReadBinding` and
  `MappingInterpretation`: active becomes exact boolean `True`, inactive exact
  `False`, and unavailable, unknown or unmapped helper state produces
  `available=False`. Registration rejects a non-boolean output contract or a
  competing producer for that same `(fact_type, Location)`; no Layer-2 guard
  evaluator or recurrence is created (Layer 5 §3.2).
- Hazard states (CA4-246): a rain `binary_sensor` mapped `on`→`True` stages as casa
  `environment.precipitation_hazard`; an `above` hysteresis over the casa wind Sensor (state class
  `measurement`) stages as `environment.wind_hazard`. A `below` hysteresis, a `total_increasing`
  precipitation input, a room Location or a numeric Sensor at either fact type rejects
  registration (§3.4).
- Privacy state (CA4-247): an `input_boolean` mapped `on`→`True` stages as `privacy.active` at the
  bathroom; the same fact at casa, a FusionRule producing it, or a second producer at the bathroom
  rejects registration (§3.4).
- Attribute rows (CA4-248): `weather.home` chosen for the `layer2.attribute.weather.wind_speed`
  template prefills an `AttributeReadBinding` of `wind_speed` with the declared source unit read
  from `wind_speed_unit`; at `casa` the ids are `outdoor_wind` / `external.wind.outdoor_wind`. An
  `above` hysteresis over it stages as `environment.wind_hazard` (§3.4 "Hazard states").
- An extension producer passes ordinary producer-claim/fact-contract staging as a Layer-2 producer
  kind (Layer 7 §4), but an attempt to register an `Interpretation`, `FusionStrategy`, or `RegisteredFormula` outside
  the core-owned frozen registries is rejected before an active generation exists. No dynamic import,
  callable lookup, or extension lock occurs during a Sensor/Fusion evaluation (§2.1/§5.3).
- All 9 entity-list mechanisms named in §1 are removed from the codebase, replaced by `Sensor`
  registrations with no residual parallel list left standing.
- Starting V3 in the presence of populated V2 options, history, checkpoints, or learned state reads
  none of them and creates no registry record from them: V3 begins with only the explicitly supplied
  new configuration and cold fact/learning stores. A retained V2 export is never an input to V3
  runtime behavior (§1.1).
- Two room sensors with the same normalized occupancy evidence kind but different stable `sensor_id`s
  register distinct `occupancy.evidence.<kind>.<sensor_id>` facts at one `Location`, are both
  addressable by one room-occupancy `FusionRule`, and remain so after one binding's HA `entity_id`
  changes. Reusing the same namespace suffix or using an HA `entity_id` as the suffix is rejected
  (§3/§2.3).
- Every `Sensor` sets `available=False`/`confidence=None` exactly per §3.2's rule, in a test that
  forces each binding-failure case (`StateReadBinding` reading `unavailable`/`unknown`, nonexistent
  `entity_id`, `AttributeReadBinding` targeting a missing attribute, and
  `CalendarWindowReadBinding` with failed Layer-0 extraction); a `MappingInterpretation(default=NO_DEFAULT)`
  `Sensor` reading a raw state absent from `mapping`; and a `CalendarInterpretation` `Sensor` whose
  current event matches no configured category — plus, to verify the two `MappingInterpretation`
  configurations are actually distinguished and not accidentally conflated, a
  `MappingInterpretation(default=<value>)` `Sensor` reading that same absent-from-`mapping` raw state
  and instead producing `default`, `available=True`; a `default=None`, a numeric or object mapping
  value, or a mapping mixing booleans and strings is rejected at staging (CA4-154).
- Registration rejects every incompatible binding/interpretation pair: calendar bindings are paired
  only with `CalendarInterpretation`, and state/attribute bindings only with mapping, numeric, or
  bucket interpretation. Numeric and bucket tests accept finite non-boolean numeric values and strict
  ASCII decimal state strings (including `12.5`, `.5`, `1e-3`, and signed forms), normalize valid
  values to `float`, and reject booleans, whitespace or
  locale-formatted strings, malformed values, `NaN`, and infinities as an unavailable Sensor with a
  diagnostic rather than a coercion, exception, or selected bucket (§4).
- A `CalendarWindowReadBinding` passes only `active_now` windows to `CalendarInterpretation`: a future
  event matching a higher-priority category cannot change the current Sensor value. Tests verify NFKC/
  casefold/whitespace-normalized `KeywordClassifier` matching, deterministic selection across multiple
  matching active events by its `priority_order`, no-match as `available=False`, and registration
  rejection for an incomplete, duplicate, or extraneous `priority_order`, an empty category list, or
  any empty normalized keyword, including whitespace-only and mixed empty/non-empty lists (§3.1/§4).
  A rejected mixed list cannot classify an unrelated summary through an empty substring. The
  classifier is also tested as a pure text-sequence function independently of
  calendar reads, proving the calendar wrapper does not duplicate matching logic.
- A single HA entity can back multiple `Sensor`s through distinct `ReadBinding`s without violating
  the registry model — verified with one `climate.*` fixture producing separate facts from its primary
  state and at least one attribute, with uniqueness enforced on `(fact_type, Location)` rather than
  on `entity_id`.
- Registration rejects every static numeric/cardinality violation in §2.4: out-of-range or non-finite
  `reliability`; empty, unordered, or prematurely open bucket definitions; an empty fusion input
  tuple; invalid `min_available`/`min_inputs`; non-positive or non-finite weights; a threshold or
  minimum available weight outside its configured-total bounds; and an invalid formula mode's
  `scale`/`floor`; and every invalid `physical_evidence.weighted_evidence` binding/index/threshold
  pair. A
  mapping output/default (other than `NO_DEFAULT`), bucket label, or keyword-classifier category that
  cannot pass Layer 1's `validate_house_fact_value` is likewise rejected in staging rather than
  failing on a later sensor cycle. A valid unit-weight quorum configuration and a valid occupancy
  configuration are accepted, proving
  validation does not reject ordinary registrations.
- Staging rejects duplicate `Sensor.sensor_id` or `FusionRule.fusion_id` even with distinct output
  claims. It rejects `FusionRule.inputs=(A, A)` before any strategy can count one observation twice:
  a unit-weight quorum cannot reach threshold 2 or an availability floor from that duplicate.
  Two separate fusions may still depend on A; a permitted FormulaStrategy may distinguish current A
  from its declared `previous_cycle` self-memory, but may not repeat either exact reference.
- `UnanimityStrategy` configuration must provide `min_available`: staging rejects an omitted value as
  well as values outside `[1, len(inputs)]`. With one unavailable input, a strict
  `min_available=len(inputs)` result is unavailable, while a deliberately lower floor evaluates only
  the remaining boolean votes; an unavailable vote is never fabricated as `False` (§5.1/§5.5).
- Every `FusionRule` strategy's confidence is computed exactly per the §5.4 table — called through
  Layer 1's pure functions, never reimplemented — verified for all five strategies including both
  outcome branches of `UnanimityStrategy` and both branches of `WeightedQuorumStrategy` (threshold
  reached and not reached), the latter specifically with a near-miss case (`weight_for` just below
  `threshold`) verified to produce *lower* confidence than a unanimous-rejection case (`weight_for`
  near zero) — the exact distinction the 2026-09-07 formula correction exists to get right.
- `UnanimityStrategy` and `WeightedQuorumStrategy` accept only exact `bool` vote values: tests verify
  `True`/`False` produce their specified outcomes, while `0`, `1`, `"on"`, `None`, and a structured
  `EvidenceValue` on an otherwise available input produce `available=False`/`confidence=None` and a
  diagnostic, never a coerced or silently excluded vote (§5.1).
- A `FusionRule` with every input `available=False` produces an `available=False` output without
  calling any confidence function, for at least one instance of each strategy.
- A `WeightedQuorumStrategy`/`UnanimityStrategy` `FusionRule` below its configured
  `min_available_weight`/`min_available` — some inputs available, but not enough — produces
  `available=False`/`confidence=None` without calling `categorical_confidence`/`combined_confidence`,
  distinct from and in addition to the fully-empty case above.
- `RegisteredFormula.compute` returning `None`, and a `FusionRule` below a `FormulaStrategy`'s
  `min_inputs`, both produce `available=False` without calling any confidence function.
- A formula receives its complete configured input sequence in stable `FusionRule.inputs` order,
  including an `available=False` fact at its original position; `min_inputs` still counts only
  available members. A formula may return a result using the other available inputs, but an
  `InheritedFormulaResult` selecting the unavailable position is rejected for that cycle with a
  diagnostic (§5.3/§5.5).
- `physical_evidence.weighted_evidence` accepts both validated shapes (`occupancy.physical` in one
  room and `occupancy.physical` at casa), returns immediate `True` from an available non-conflicted
  `primary` source only when its Sensor admission is `immediate`, and returns `False` only after every
  required-for-false group contributes an available `False` vote and the false score reaches the
  configured threshold. A corroborating source cannot take the primary shortcut. Two inputs from the
  same correlation group never add two votes; a group with contrary observations contributes neither.
  With no true dwell, a corroborating group alone cannot reach the true threshold; with a positive
  true dwell, that same explicit confirmation path is legal.
- Core-generated casa occupancy (CA4-194): one occupied Room makes `occupancy.physical` at casa
  `True` in the same cycle, an exterior Room included; the house reads `False` only when every
  available input reads `False`; phones alone never produce `True` but keep the house from reading
  `False`; one corroborating casa Sensor alone cannot produce `True`, two independent ones can; a
  Room without a producer is excluded with a diagnostic; a house with no input, or with
  only inputs that cannot reach the true threshold (only Person inputs, one corroborating casa
  Sensor), produces `available=False` with a diagnostic naming them; an administrator-authored casa `occupancy.physical` rule or
  the `fusion_id` `casa_occupancy` is rejected; adding a Room producer changes the generated
  fingerprint and keeps an edited `stability`.
- Core-generated room occupancy (CA4-196): one `immediate` evidence Sensor makes the Room's
  `occupancy.physical` `True` in the same cycle; the Room reads `False` only when every evidence
  group reads `False`, after the 120 s default exit dwell, also when a Sensor's `reliability` is below
  `1`; an unavailable `required` group keeps the Room from reading `False`; one corroborating Sensor alone yields
  no rule and a diagnostic, two independent ones generate it; two Sensors in one correlation group
  count once; an administrator-authored room `occupancy.physical` rule or a `fusion_id` starting with
  `room_occupancy.` is rejected; adding an evidence Sensor changes the generated fingerprint and keeps
  an edited `stability`; a Room without a confirming rule is not a casa input.
- Unreliable evidence (CA4-204): with an `immediate`/`sufficient` mmWave and a `corroborating`
  camera, the camera unavailable and the mmWave `False` make the Room `False` after the exit dwell,
  and a later mmWave `True` is an available `False -> True` transition; the camera `True` with the
  mmWave `False` keeps a committed `True` (continued, no exit dwell armed) and keeps a committed
  `False`; with only `required` groups, one unavailable group continues the committed value; a
  conflicted group, every group unavailable, or no previous value (first cycle, unclean restart)
  yields `available=False`; a continued result has `continued=True`, `Provenance.evidence
  ["continued"]=True` and the confidence of its agreeing votes, zero without one; a `sufficient`
  casa Sensor `False` with every Room `False` and no phone `home` makes casa `False`, and one Room
  `True` or one phone `home` prevents it; `physical_evidence_vacancy` on a non-evidence Sensor is
  rejected and `None` stages as `required`; the room shape without its self input, or with it
  bound, is rejected; the health diagnostics report the unavailable, disagreement and continued
  shares of §2.6.2 and change no fact.
  A new evidence sensor is added through a binding with no formula-code change. A low-confidence sole
  immediate primary source produces `True` with correspondingly low categorical confidence (§5.3).
  Numerical fixtures prove `true_weight=2, confidence=0.2` yields `0.2`,
  zero confidence yields zero without a zero denominator, an independent
  opposing `false_weight=1` yields `0.4/3` when immediate admission still
  selects `True`, and two correlated votes or a conflicted group are counted
  at most once or not at all. A weight greater than one never yields
  confidence above one.
  A fast/confirmed Initial-V3 fixture stages exactly one physical-output
  fusion with one immediate primary and two independent corroborating groups
  whose combined maximum reaches `true_threshold`, while each group alone
  cannot. It produces a same-cycle `True` from the immediate primary or the
  independent quorum, and prevents same-group duplicates from forging a
  true quorum; no
  intermediate `FusionRule` input or extra physical output is staged.
- Each `FormulaConfidenceMode` is verified independently: a continuous result calls only
  `continuous_confidence` and rejects missing `scale`/`floor` or a non-finite numeric value/dispersion;
  a categorical result calls only `categorical_confidence` and rejects invalid `support`/`total`; and
  an inherited result copies only the indexed available input's confidence and rejects an out-of-range
  index. A result variant that disagrees with its registered mode produces
  `available=False`/`confidence=None` plus a diagnostic, never a guessed confidence (§5.3).
- A `Stability(to_true=None, to_false=Window(seconds=N))` `FusionRule` commits a transition to
  `True` the same cycle the candidate first appears, and a transition to `False` only after the
  candidate has held for `N` seconds — with a test that flips back to `True` mid-window and verifies
  the pending transition is discarded, never partially applied. A positive-dwell transition commits
  from its own one `AtJob` deadline even when no unrelated HA event or periodic fallback occurs; the
  deadline callback re-evaluates current in-memory inputs and cannot commit its arm-time candidate
  after a newer input, token, or generation invalidated it (§5.2).
- A same-value available fusion output with confidence `0.9` then `0.2`
  publishes the second fingerprint without a new dwell. A precedence
  handoff between two available inputs with identical value/confidence
  publishes a changed stable route fingerprint, while repeated evaluation
  of the same route does not. `available=False` then `True` never reads the
  unavailable fact's value; it follows the candidate's ordinary `to_true`
  dwell. A changed source route while a different value is pending does not
  extend its timer; the deadline commits the fresh full fingerprint only if
  the pending value remains valid.
- Staging computes `StabilityPathSummary` without adding runtime work: a 120-second room false dwell
  feeding a 60-second zone false dwell reports a deterministic
  `to_false_delay=Window(seconds=180)` path, while the
  all-`None` true path reports `None` for zero elapsed time. Every positive summary delay
  is a `Window`, never a scalar-seconds field. A `previous_cycle=True` input does not add to either same-cycle
  cumulative delay, and equal candidate paths use stable `fusion_id` tie-breaking (§5.6).
- A candidate becoming unavailable cancels a pending true/false transition, so it can never commit
  from interrupted evidence. With `unavailable_grace=Window(seconds=30)`, the last committed available
  output is retained without per-cycle writes; a fresh candidate cancels the one armed deadline, while
  an unchanged unavailable candidate emits exactly one unavailable fact at expiry. A restart or
  impacted registry reload cancels the grace rather than extending it, and no-grace/security rule
  emits unavailable immediately (§5.2).
- A superseded dwell/grace `AtJob` callback carrying an old `FusionRuleRuntimeState` token cannot
  commit a fact after a newer candidate has re-armed or cancelled it. Runtime state is absent after a
  simulated restart and only direct/transitive impacted fusion ids lose it at a registry reload; no
  test needs a Layer-0 history-buffer lookup to evaluate or clear it (§2.5/§5.2).
- Every `RegisteredFormula` registration is reviewed against §2.2's no-blocking-I/O contract before
  being merged — a checklist item, not an automated test (this cannot generally be verified at
  runtime). The same checklist item applies, and is checked, for every new `Interpretation` decoder
  (§4) and every `FusionStrategy` combination implementation (§5.1) — §2.2 names all three as hot-path
  execution points, not `RegisteredFormula.compute` alone; corrected 2026-09-08, this criterion
  previously only covered the third.
- Formula bootstrap rejects a duplicate id, empty implementation version, or registration after the
  registry is frozen. Candidate staging rejects an unknown formula, non-canonical/oversize/deep
  configuration JSON, a compiler rejection, or a binding rejected by its pure validator before any
  cycle runs; a malformed `physical_evidence.weighted_evidence` payload (wrong field shape/value,
  output, location, input namespace/order, source evidence profile/correlation compatibility, or
  `previous_cycle=True`) therefore never reaches `compute`.
  A test adds a second formula with a different compiled configuration type without changing any
  FormulaStrategy configuration union, and verifies its compiler runs once during staging rather than
  during evaluation.
  A simulated formula-version upgrade impacts and resets only its dependent/transitive FusionRules,
  force-writes their retained facts under the new configuration fingerprint, and leaves an unrelated
  FusionRule's stability and previous-cycle memory intact (§2.5/§5.3).
- `FormulaStrategy` additions (a new `RegisteredFormula` entry) require no change to `FusionStrategy`
  or to any code that pattern-matches on it, verified by adding a second formula in a test without
  touching the union type.
- `environment.solar_incidence.v1` stages separately for a north-facing and south-facing
  opening, freezing each resolved orientation and topology fingerprint. A missing
  orientation (Layer 1 `CompassOrientation` admits no other value), duplicate binding, wrong room, missing angle fact, or irradiance-mode
  input without the declared canonical W/m² unit fails staging. Geometry mode yields a
  dimensionless proxy and cannot claim W/m² exposure. At or below zero solar
  elevation, the geometric direct component is zero even for a matching
  opening azimuth (§3.6/§5.3; Layer 3 §4.8.2).
- `numeric.difference.v1` with indoor 26.0 C and outdoor 22.5 C yields 3.5 C at the minuend's
  Location with the lower input confidence; it rejects mismatched units, a third input or a
  previous-cycle input, and publishes unavailable when either input is unavailable.
- `numeric.hysteresis_condition.v1` rejects wrong source kind/unit, wrong
  output kind/Location, missing or misplaced previous-cycle self-reference,
  equal/reversed thresholds for its direction, non-finite thresholds and extra
  configuration. For `above` with entry 400 and exit 300, 400 establishes
  `True`, 350 retains a valid previous boolean, and 300 establishes `False`;
  `below` reverses the inequalities. An unavailable numeric input publishes
  unavailable even with remembered `True`; an unknown previous value at 350
  stays unavailable on first startup or unclean recovery. A clean matching
  snapshot may preserve 350's previous state. Boundary results inherit the
  current numeric confidence; middle-band results inherit the lower of that
  confidence and valid previous-output confidence. No Layer-2 dwell is added
  when this fact triggers a delayed Reaction (§5.3, §5.8).
- `environment.humidity_ratio.v1` stages with either a bound pressure fact or a finite
  positive reference pressure, never both or neither. A missing required live pressure
  makes fact mode unavailable without falling back to the reference form; incorrect
  units, duplicate binding, non-finite output and impossible vapor/total pressure fail
  admission or evaluation as specified in §5.3.
- Every light entity a reaction commands is registered as an `Actuator` with `actuator_role="light"`,
  with no reaction's `entity_steps` duplicating a raw light `entity_id` outside the registry —
  `actuator_role` itself is never validated against a closed set (§6), so this checks usage, not
  membership in an enum that doesn't exist.
- Registering a set of `FusionRule`s whose `inputs` form a cycle (directly or transitively through
  another `FusionRule`'s `produces`) is rejected at registration time, loudly, never accepted and
  never discovered only at evaluation time.
- The registration-time topological sort produces a per-cycle evaluation order in which every
  `FusionRule` runs strictly after every other `FusionRule` whose output it consumes, verified for a
  chain at least 3 levels deep.
- A `FusionRule` chained onto another `FusionRule`'s output correctly excludes it from its confidence
  computation when that input reports `available=False` (§5.5), with no special-casing versus a
  `Sensor`-produced input.
- Registering a `Sensor` or `FusionRule` whose `(fact_type, where)` collides with an already-registered
  state producer's is rejected at composition time, loudly, never accepted (§2.3) — verified for a
  `Sensor`-vs-`Sensor`, `Sensor`-vs-`FusionRule`, and `FusionRule`-vs-`FusionRule` collision.
- A candidate registry generation that changes a Zone and thereby invalidates a Fusion coverage check
  is rejected without changing the active generation. A valid semantic change to a Zone, Sensor
  binding/interpretation/unit contract/source-age gate/numeric bounds/reliability,
  FusionRule inputs/strategy/stability, or formula version swaps
  only between cycles, resets `Stability` and prior-cycle output memory only for its full
  direct/transitive current-cycle impact set, force-emits retained
  impacted facts with their new semantic configuration fingerprint, and emits `available=False` for a
  removed producer claim, carrying the removed producer's `FactSource` and its predecessor-generation
  configuration fingerprint in the first cycle under the new generation (CA4-186); an unrelated
  FusionRule retains its pending stability and prior-cycle input.
  A display-name-only change preserves that unrelated runtime state and produces no forced fact write
  (§2.5).
- A Layer-2 registration attempting to use a fact type claimed by another layer — specifically
  `manual_hold.lifecycle` — is rejected before evaluation; a
  `FactRef` to an event fact is rejected for both current-cycle and `previous_cycle` use (§2.3/§5).
- A `WeightedQuorumStrategy` whose `weights` contains a `FactRef` absent from its own `FusionRule`'s
  `inputs` is rejected at registration time (§5.1); an input present in `inputs` but absent from
  `weights` is confirmed to default to weight 1.0.
- Staging rejects a numeric/bucket `Sensor` without a
  `QuantitativeUnitContract`, with an unregistered conversion for differing
  source/canonical units, or with a canonical unit incompatible with a
  staged typed consumer. A state binding staged for `°C` that later reads
  `°F` or no unit reports `available=False`/`confidence=None` and a drift
  diagnostic; it never publishes raw `68` as canonical Celsius. A binding
  explicitly staged with a registered `°F`→`°C` converter publishes
  canonical `20` from `68 °F`. The same rule covers `0.5` fraction versus
  `50` percent and converts before bucket thresholds. An attribute without
  applicable HA unit metadata needs its own developer-declared source unit
  and attribute binding; unrelated entity metadata cannot supply it.
  A nonquantitative metadata mismatch remains diagnostic-only (§3.3).
- A `DirectStrategy` `FusionRule` registered with anything other than exactly one `FactRef` in
  `inputs` is rejected at registration time (§5.7); one registered validly produces output at the
  same `Location` as its single input, verified by a test. A `DirectStrategy` `FusionRule` with
  correct arity (exactly one input) but a configured `where` that doesn't match that input's
  `Location` is also rejected at registration time — a distinct failure mode from wrong arity, tested
  separately.
- A `UnanimityStrategy`/`WeightedQuorumStrategy`/`FormulaStrategy` `FusionRule` whose `where` is not
  equal to or coarser than the join of its `inputs`' source locations is rejected at registration time
  (§5.7) — verified for a `zone` destination missing one input's room from that `Zone`'s `room_ids`,
  and confirmed to succeed for a valid `casa` destination regardless of input locations. A formula
  with a declared destination rule is checked against that rule instead: an indoor-minus-outdoor
  `numeric.difference.v1` stages at the living room and is rejected at `casa` or another room; a
  solar-incidence output stages only at its opening's owner room.
- A `PrecedenceStrategy` `FusionRule` with `inputs` at heterogeneous, unrelated locations — including
  one coarser than its own declared `where` — registers successfully, confirming §5.7's exemption for
  this strategy is not accidentally enforced by the same check as the three aggregating strategies.
- A `Sensor` registered with `reliability=0.85` reports `confidence=0.85` while `available=True`, and
  `confidence=None` while `available=False` regardless of `reliability` — verified across an
  availability transition on the same `Sensor`, to confirm `reliability` never leaks into a fact that
  has no observation to attach it to (§3.2).
- A `Sensor.related_opening_id` is accepted only for a room-scoped Sensor whose room is the owning room
  of an existing Topology opening; unknown openings, a different owner room, or a `casa`/`zone`/`rooms`
  Sensor are rejected during staging. A derived opening-specific fact with sources related to different
  openings is likewise rejected for environmental binding (§3/Layer 3 §4.8.2).
- A `Sensor.related_opening_id` or `Actuator.opening_id` naming a `passage` is rejected during staging
  (CA4-104).
- A live mismatch of a Sensor's applicable registered `unit`, `expected_device_class`, or
  `expected_state_class` emits the corresponding source-shape diagnostic without changing that
  cycle's fact. A malformed raw value still follows the independently tested interpretation-failure
  path, confirming that a metadata diagnostic never silently changes fact semantics (§3.2/§3.3).
- Actuator suggestions (CA4-197, CA4-220): a `light` entity in a Room's HA area yields one suggestion with the
  `ha_light_v1` channel prefilled; a `switch` entity yields none, and its purpose template asks whether it controls a
  light and prefills the `ha_switch_v1` channel only on "yes"; a `cover` entity, with no row, yields
  none; a Hue room group `light` whose `entity_id` attribute lists two lamps yields none, while each
  lamp yields its own; a `binary_sensor` group of two PIRs with device class `motion` yields no
  occupancy evidence candidate, while each PIR yields its own; an entity that is already an `Actuator`'s `entity_id` yields none; a Sensor's entity still
  yields one; a second light in the Room gets `<room_id>_light_2`. A switch Actuator with the
  `ha_switch_v1` channel produces the same `light_state_v1` channel-state stream as a light.
- HA-assisted discovery produces no Sensor until the admin accepts a candidate. A temperature-shaped
  state reading may prefill a candidate's binding, unit, and source-shape expectation, but cannot
  register an indoor/outdoor location without the explicit admin decision. A `weather.*` entity
  produces independent attribute-binding candidates, and an AQI or helper candidate is rejected for
  an `outdoor_air_quality` guard until an explicit scale/normalizer or accepted helper output defines
  the required meaning (§3.4).
- A `binary_sensor` with device class `motion`, `occupancy` or `presence` in a Room's HA area yields
  one `review_required` occupancy evidence candidate with the §3.4 prefill; accepting it without a
  Room, `<kind>` and admission is rejected; an entity already bound by a Sensor yields no candidate;
  a second entity of the same device gets the same `correlation_group` and the next free `sensor_id`
  (CA4-196).
- An actuable channel with fixed-duration holds requires a positive configured `hold_duration`;
  two fixed-duration channels on one Actuator read that same Window but arm
  independent deadlines from their own hold activation instants (Layer 0 §13).
  Next-step release requires a descriptor with stable future step identity and
  a versioned Layer-5 normal-exit contract for canceled or exhausted programs;
  staging rejects either missing contract. A light or HVAC Actuator staged only for the Initial-V3
  presence-simulation or comfort-trajectory descriptor, respectively, may omit `hold_duration` because
  both declare next-step release; staging requires the positive Window if any fixed-duration Reaction
  also uses that Actuator. An unsupported selective
  scope rejects staging. Restart clears all live holds and the first returned observation cannot
  create one (Layer 0 §6).
- An `Actuator` whose `power_recovery_policy` is `"reconcile"` contributes a coalesced
  per-channel, per-facet desired-target checkpoint only after an accepted target change;
  `"never"` contributes none and
  `"require_confirmation"` reaches Layer 0 recovery as a proposal, not an automatic `ApplyStep`
  (Layer 0 §7.4).
- Registration rejects duplicate `actuator_id`, two Actuators claiming one `entity_id`, and an unknown
  or room-mismatched `opening_id`; accepts a room light with no `opening_id` and two endpoints sharing
  one `device_id`. Reload removing an Actuator or rebinding its stable id to another `entity_id`
  deletes the old recovery target rather than migrating it (§2.4/§2.5/§6).
- An `ApplyStep` targeting an Actuator resolves exactly that record's `entity_id` at the execution
  boundary and rejects a caller-supplied entity/device/area/label target selector. A four-command
  Reaction yields four ordered, individually provenanced steps, including when two commands address
  the same Actuator; HA, not Heima, accepts or rejects each actual service/parameter combination (§6).
- A `WeightedQuorumStrategy` with every `weight=1` and `threshold=1.0` produces exactly the same
  outcome as the removed `BooleanSetStrategy(mode="any")` across every tested availability scenario
  (§5.1), confirming the redundancy that justified dropping it.
- A `FactRef` with `previous_cycle=True` is accepted only for a FormulaStrategy's exact self-reference
  and only when its core `validate_binding` permits it; staging rejects every non-formula, non-self,
  or formula-disallowed prior-cycle input. The accepted self-memory reference contributes no edge to
  §5.6's cycle-detection graph (§5.8).
- On a `FusionRule`'s first evaluation, or the first evaluation after a simulated unclean restart,
  a `previous_cycle=True` input resolves `available=False`; on the next in-process cycle it resolves
  from the sealed in-memory `PreviousCycleSnapshot`. A simulated clean shutdown/restart pre-hydrates
  the declared key before the first DAG and returns the last successfully committed value without a
  formula-side disk read; a durable-batch failure while the process survives does not interrupt the
  in-memory result (§5.8).

- Light compensation (CA4-222): a kitchen with lux Sensors `cucina_illuminance` and
  `cucina_illuminance_2` and two light channels derives `light_compensation.cucina_illuminance`
  and `light_compensation.cucina_illuminance_2`, each with both channels and its own self input; a
  terrace (`enclosure="exterior"`) with a lux Sensor and a light derives one too; a `casa` lux
  Sensor derives none; an administrator-authored producer of a compensated fact is `conflict`.
  Before adoption the compensated value equals the reading. With an adopted artifact whose
  `{luce_cucina, luce_finestra_cucina}` `on` cell is 562 lx, both lights on and a 738 lx reading
  give 176 lx; after both go off, the 738 lx reading whose `when` predates the edge keeps the
  previous value until a later reading (284 lx) gives 284 lx. A cell above `ceiling_lx` is
  unusable; an unavailable channel is left uncompensated.
- A formula that reads an `actuator.channel_state.*` fact at a position its validator does not
  permit, or any other strategy with such an input, is rejected at staging; a light channel
  removed from the Room is a `breaking` impact on its compensation rule (§5.3, CA4-222).

---

## Related documents (background only, not required reading)

This spec incorporates and formalizes decisions originally captured in this planning branch's own
`v3_sensors_actuators_draft.md` (Layer A/B, Actuator), `v3_architecture_recap.md` (Layer 2), and
`v3_backlog.md` (the Sensor/FusionRule/Actuator grounding pass, AR-4's `FormulaStrategy` resolution,
and the `combined_confidence` correction). Where this document and any of those differ, this document
is the current word for Layer 2's v3 design.
