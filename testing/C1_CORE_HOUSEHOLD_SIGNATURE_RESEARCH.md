# C1 core household producer signatures — research checkpoint

Date: 2026-10-25. Authoritative planning worktree: `aa8ed5ba`, clean and read only.

## Scope and finding

Layer 0 §4.7 compares each declared consumer with its producer's value contract and
execution semantic fingerprint. Layer 2 §2.5 defines a fingerprint in general as the
resolved fields that affect value, availability, confidence, provenance, temporal
behavior, or spatial coverage. It does not provide an exact fingerprint projection or
core implementation version for the static `presence.household` claim with no tracked
resident, or for the `household.guest_stay` and `household.planned_absence` producers.
Their value contracts **are** defined: boolean for `presence.household` (Layer 2
§2.8.1), and `structured(household.guest_stay.v1)` and
`structured(household.planned_absence.v1)` for the two declared facts (Layer 2 §2.9,
CA4-155). A value schema version is not an execution semantic version.

No extractor was implemented: choosing a constant version or hashing the whole
Layer-2 definition would silently set policy for code upgrades and would misclassify
unrelated edits.

## Current code boundary

- `person_producers.py` creates a generated `FusionRule` when at least one resident
  is tracked. Its existing Fusion fingerprint can represent that case. With zero
  tracked residents it creates only `StaticStateClaim`, without an execution
  fingerprint; activation emits an unavailable state fact and diagnostic.
- `declared_context_staging.py` stages the calendar sources, classifiers and guest
  room defaults and exposes the two schema contracts. It does not expose producer
  execution fingerprints. `guest_stay.py` and `planned_absence.py` contain the core
  evaluation semantics but no version declaration.
- `registry_definition_fingerprint.py` stores all definitions and resolved Person,
  Sensor, Fusion and Actuator fingerprints. It has no resolved core household
  fingerprint entries. `registry_producer_signatures.py` intentionally excludes
  core static context claims.

## Counterexamples the missing projection must settle

| Change | Required impact question |
|---|---|
| Rename an unrelated Sensor or Room | The two household producers should retain their own signatures; a whole-generation hash would change them. |
| Change guest calendar keywords, source ids, or default guest rooms | `household.guest_stay` may change values or availability; its signature needs the relevant resolved configuration. |
| Change planned-absence calendar keywords or source ids | `household.planned_absence` may change interval selection or availability. |
| Change guest defaults alone | Planned absence should remain unaffected. |
| Upgrade guest-stay or planned-absence core evaluation code with unchanged declarations | The relevant producer must change semantic fingerprint if its behavior changes; no current core version expresses this. |
| Move from zero to one tracked resident | The static unavailable claim becomes a generated FusionRule; the signature and downstream impact must reflect the producer change. |
| Change only untracked resident metadata while tracked count remains zero | The unavailable producer's signature should not change unless that metadata affects its specified behavior. |

## Dependency for implementation

The core producer owner needs a reviewed, versioned semantic projection for each
declared household fact and for the zero-tracked unavailable producer. The projection
should name its exact resolved configuration inputs, relevant fixed policy/version,
and any scope/coverage dependencies. It must be persisted or reproducible from
archived declarations plus the old implementation version so a code upgrade can
compare old and new semantics. Once that boundary exists, a pure extractor can add
these three claims to the composed impact index without inventing a fingerprint.

No code or runtime test was run for this research-only checkpoint.
