# R2b staging error evidence

Scope: Routine and guard-profile staging, Layer-5 payload decoding, light-state translation,
saved Layer-5 restaging, preview and validate-edit attribution. The removed heuristics no longer infer
codes, pointers or edit identity from exception text. A Sensor location check was also typed:
without it, a missing Room escaped through `compose_fact_producers` after the adapter fallback
was removed.

The Layer-0 §4.7 codes and `min`/`max`/`reference_kind` params are explicit. Paths are RFC 6901
pointers into the edit payload. Routine and guard-profile failures bind to their own Layer-5
edit; saved archive errors have no edit and no path. Preview and validate-edit return
`invalid_format` for an unbound failure; a stale base still returns `conflict`.

Decision table: malformed shape/type → `required`/`invalid_type`; unsupported descriptor or
light translation → `unsupported`; absent Room/Actuator/channel/guard claim →
`unknown_reference`; invalid Routine values → `invalid_value`/`conflict`; bundle count and
delay bounds → `out_of_range`. The single `_assert_staging_failure` helper checks code, path,
params and all three edit identity fields together. Parameterized tables cover each reachable
Routine check, archive validation, and candidate-dependent references. Boundary values include
0/1/8/9 bundle members, 59/60-second
minimum, 3600/3601-second maximum and an invalid millisecond fraction. The payload guard
mutates every pointer of immediate and delayed Reaction and guard-profile edits with
delete/null/int/negative/empty/list/dict/bool/text; each rejection is typed and already bound.
The guard found an unhashable `timing_path_id` list; an explicit type check fixes it. Whole-payload
cases found an untyped Layer-5 decoder `AttributeError`; payload shape is now checked before diff.

MC/DC: the changed delay-path checks are independent (unknown path, member count, trigger
direction, maximum type); the guard and targeted tests exercise each while the other
conditions stay valid. Property-style invariant: the pointer mutation sweep uses a fixed
variant set, and no rejected edit may produce an untyped or unbound failure.

mutmut not required (rule change 2026-11-04). Raw last completed run before the final tests:
1,370 generated, 877 killed, 493 survived; no survivor classification required.

Gates: 5,187 V3 passed; Ruff format/check, mypy (309), code economy and diff check green.

The broad search `rg -n "str\(error\)|in detail|_FIELD_HINTS" custom_components/heima/v3`
still finds unrelated diagnostic text logging and websocket error messages; those sites do not
derive a staging code, path or edit identity from the message. The staging modules and both
change-set adapters have no text-derived attribution.
