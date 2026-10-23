# C1: core Formula registry boundary — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.3. `CoreFormulaRegistry` accepts concrete `RegisteredFormula` records only before freeze, rejects duplicate ids and late registration, then exposes an immutable O(1) map. Each registration validates its semantic implementation version, available-input floor, confidence mode, required callbacks, and continuous-only scale/floor. `freeze_formula_configuration` validates an object-or-None RFC-8785 projection, 16 KiB byte bound and eight container levels, and deep-freezes nested objects/arrays before a core compiler receives them. The registry carries result variants and a validator-returned explicit self-memory permission set; no admin or extension registration surface is wired.

Five-method evidence:

- **Decision table:** before/after freeze, duplicate/unknown id, continuous/categorical/inherited modes, object/None configuration, mutable nested source.
- **Boundaries:** `min_inputs` zero versus one, scale zero versus positive, floor outside `[0,1]`, 16 KiB size, eight versus nine container levels.
- **MC/DC:** freeze state and duplicate id independently reject registration; confidence mode and scale/floor presence independently determine validity.
- **Property based:** generated ordered integer arrays remain unchanged after caller mutation of the original list.
- **Mutation:** three selected mutants killed: late registration, missing size bound and mutable configuration alias.

Focused 10 and full V3 3,405 passed with seed 3145 and the session-local Hypothesis no-deadline profile; Ruff lint/format, mypy 149 sources and diff check passed. This is the registry boundary only: Fusion binding resolution, core formula implementations, result validation and runtime compute remain open C1 work.
