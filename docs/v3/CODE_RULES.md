# V3 code rules

These rules expand the mandatory principles in root `AGENTS.md`. They govern code changes in this V3 worktree. The live Layer 0–6 specs in the planning worktree own product behavior; this file does not add new V3 behavior. The existing `CONTRIBUTING.md` supplies English language and Ruff conventions. The approved five-method testing requirement lives in `DEVELOPMENT_POLICY.md`.

## Understand and preserve contracts

Before changing implementation, trace the affected behavior through callers, consumers, stored state, existing tests, and downstream effects. Compare code, tests, and documentation as evidence; do not assume that any one of them is automatically correct when they disagree. Identify the owning specification and the exact externally observable contract. Expose an incomplete or contradictory requirement instead of choosing silently.

Keep framework code at the boundary. Domain calculations should take explicit, typed inputs and return explicit outputs. Keep Home Assistant `State`, `Entity`, `ConfigEntry`, `DataUpdateCoordinator`, service calls, and other framework objects out of domain logic where practical. Concentrate I/O, network, filesystem access, Home Assistant access, and mutation in named boundary components. Do not introduce blocking file access, synchronous HTTP, `time.sleep()`, or heavy CPU work into Home Assistant's async event loop.

Make configuration, clock, cache, state, and dependencies visible at construction or call sites. Avoid mutable global state, implicit singletons, and ambient dependencies. Prefer pure deterministic functions for domain decisions. Use dataclasses, enums, `StrEnum`, `TypedDict`, `Protocol`, and type aliases where they express real domain constraints; avoid indiscriminate `dict[str, Any]`, free-form strings, or anonymous records. A specification-defined generic field such as `HouseFact.value` remains valid only with its specified validator and shape constraints.

Separate mechanisms from thresholds, weights, and policy decisions. Give each rule one authoritative owner. Use the smallest **correct** change: preserve behavior and contracts, even when doing so takes more lines than the smallest diff.

## Pragmatic design principles

- **Single responsibility:** give each module, class, and function an identifiable purpose. Split only when it improves understanding or testability.
- **Open/closed:** prefer a localized extension over repeated edits to stable central code when that reduces risk; do not create a framework for a single hypothetical extension.
- **Liskov substitution:** an implementation or subtype must preserve the full input, output, error, and state-transition contract of the type it replaces.
- **Interface segregation:** expose the narrow capabilities each consumer needs; avoid forcing a consumer to depend on unused methods or state.
- **Dependency inversion:** keep high-level domain logic independent of Home Assistant, I/O, and concrete storage implementations where this avoids coupling.
- **DRY:** deduplicate domain knowledge and policy rules, not merely similar syntax. Temporary duplication is preferable to an abstraction that joins semantically different behavior.

Use names from the domain. Prefer focused functions and readable control flow; reduce deep nesting and use guard clauses when they clarify intent. Make Boolean meanings explicit; replace unexplained numeric and string literals with named domain concepts. Avoid generic `Manager`, `Helper`, `Utils`, `Data`, and `Info` names when a precise concept exists. Comment why a non-obvious rule exists, not a line-by-line description of what the code does. Represent errors, degraded states, and valid absence of evidence explicitly. Prefer composition to inheritance without a strong “is-a” relationship. Avoid premature optimization and premature abstraction. Favor readability, determinism, testability, and observability.

## Runtime validation only at trust boundaries (P-12, approved 2026-10-28)

Inside the V3 package, static typing is the type contract: mypy checks every V3 source. Do not re-check at runtime what mypy already proves. Validate a value once, where it enters the system, and let downstream code trust the typed object.

Keep runtime type and shape validation only where one of these holds:

1. **Trust boundary:** Home Assistant states, attributes, events and service data in `adapters/ha/`; rows or JSON decoded from SQLite or storage (`storage/decode_*`, `storage/read_*`, codecs); config-entry, options and administrative input.
2. **Spec-owned value contract:** the Layer 1 numeric domain (F-04: `bool` is not an `int`, finite floats, integer range), `HouseFact.value` validators, inputs to the canonical-JSON projection (F-02).
3. **Construction or immutability contract:** private constructors behind an approved entry point (F-01), frozen mappings and tuples (F-03).

Do not add these, and remove them in code you touch:

- `type(x) is not C` or `isinstance` guards that raise `TypeError` on parameters, fields or return values whose type is declared and checked by mypy.
- Exact-type checks that reject subclasses or test doubles of internal collaborators (queues, writer hosts, registries, candidates, owners). Python cannot make in-process objects unforgeable, so such a check grants no authority and breaks substitution. If a spec requires an unforgeable proof, write a clarification; do not emulate it with a type check.
- Tests whose only assertion is that an internal callable raises `TypeError` for a wrongly typed argument.

Semantic invariants are not affected. Non-empty IDs, uniqueness, positive windows, ranges, reference resolution and closed-enum membership of decoded values stay as explicit `ValueError` or domain errors, with tests.

## Code economy (P-13, approved 2026-10-28)

Write correct code, not more code. A new mechanism (module, class, owner, registry, stager) enters only together with the production path that uses it in the same slice: a production caller reachable from the HA entry point, or the one staged consumer named in `DEVELOPMENT_PLAN.md` for the current phase. "Prepared for later" code without a consumer is not written. Spec completeness for a contract is reached when its consumer exists, not before. If a slice needs a mechanism whose consumer does not exist yet, stop and ask the developer.

`scripts/v3_code_economy.py` reports the code-economy metrics (P-15). A metric under a ratchet must not get worse in a slice without a reason recorded in the commit message.

## Test support code (C-04, approved 2026-10-28)

A test module never imports private `_helpers` from another test module. Shared builders and fixtures live in `tests/v3/support/` (plain modules with public names) or in a package-level `conftest.py`. A helper used by a single module stays private in that module.

## Errors, refactoring, and public boundaries

Catch the narrowest useful exception and handle it visibly; never use `except Exception: pass`. Distinguish technical failures from valid domain results such as insufficient data, no valid candidate, or low confidence. A refactor preserves observable behavior unless the task expressly changes it. If a feature or fix requires broad refactoring, limit the necessary edit or surface a separate task.

V3 starts clean: do not migrate V2 configuration, history, runtime state, or learning into V3. Once a V3 public contract exists, treat changes to it as potentially breaking and assess them explicitly. Review `unique_id`, entity and device identifiers, entity semantics, config-entry data/options, V3 migration schemas, states, attributes, services/actions, diagnostics, and saved data before changing them. Record the affected consumers and the compatibility or cutover decision; never add V2 compatibility implicitly.

From closed beta 0 on (developer decision 2026-12-03), every build keeps the committed configuration, history and stored state of any earlier released beta build. A stored-format change (manifest, layer archives, SQLite schemas, HA storage helpers) ships with its migration through the Layer 0 §4.7 code-upgrade path and a test that loads data written by the previous released build. A change that cannot migrate stops for a developer decision before code.

## Verification evidence

Each test must exercise a specified behavior, requirement, invariant, boundary, error condition, state transition, regression, or meaningful property. Coverage percentage is not the primary objective; do not add tests solely to execute uncovered lines. For a bug fix, demonstrate the new regression test failing on the previous implementation for the expected reason before applying the fix. Apply the five testing techniques in `DEVELOPMENT_POLICY.md` to changed code as the proportional-rigor rule (P-14) requires: always for decision, safety, authority, persistence-integrity and temporal logic; focused behavioral tests for wiring and plumbing.

Before reporting completion, inspect the diff for unrelated changes; run focused tests, the relevant suite, lint, type checking, format check, and pertinent Home Assistant integration tests. Report each result and any unavailable validation. Do not claim a structural check or coverage percentage proves contract behavior.
