# I6c change set evidence

- Scope: Layer 8 §§6.2–6.4 and CA4-181/S1–S3. The browser retains canonical edits, previews three blocks, applies with a retry-stable `operation_id`, rebases safe edits after an exact-base conflict, and warns on page unload.
- `ObjectDiff` now has owner, kind, id, operation and ordered RFC 6901 leaf paths. Array indices and escaped pointer segments are tested. The object query includes the same definition fingerprint used by successor staging so rebase compares exact object versions.
- Rebase conflicts remain visible. The current add-only authoring forms let an administrator edit a colliding add or discard it; no silent overwrite occurs. Replace/remove conflict authoring is outside the current form scope (D-I6-4).
- Focused Python: 134 passed. Node: 18 passed. Full V3: 5,383 passed; Ruff format/check, mypy (313 source files), economy, diff-check and CA4-181 coverage passed.
- Isolated HA V3 lab: first-start Room diff, apply, exact `operation_id` replay, stale-base rejection, object fingerprint and served bundle passed. The runner restored the config byte for byte and revoked temporary credentials. One intermediate run reached HA before websocket registration; the acceptance script now waits for that registration, and the rerun passed.
- C-08: `mutmut run 'custom_components.heima.v3.runtime.object_diff.x_object_diff*'`; 103 selected mutants, 103 killed, zero survivors. The shape conversion includes decisions, so C-08 applies; frontend state transitions have focused decision-table tests under `node --test`.
- A full-gate Hypothesis source-age-gap test failed once independently of this slice and passed on its focused rerun. The final full gate passed.
- Public HA surface: `objects/list` and `objects/get` add a `fingerprint` field; preview `changes` changes from top-level map to the specified `ObjectDiff` list. No stored schema, entity identifier or authority behavior changed.
