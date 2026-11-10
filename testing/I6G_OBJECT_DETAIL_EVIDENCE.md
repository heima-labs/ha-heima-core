# I6g object detail and edit

I6e source: `I6E_CLAUDE_VERIFICATION.md` accepted the panel-built I4h house,
with `lab_casa_physical.stability.to_false=null` versus reference `1`.

The inspector renders the saved editable definition from `objects/get`, including
`null` and empty values. All seven I6 forms prefill from it and stage fingerprinted
`replace`/`remove`; Reaction name alone remains `rename`. All operations use
I6c validation, change-set bar, preview, impact and apply. No new websocket
command or public HA identity was added. Layer-2 `$fields` projections become
complete staging payloads by kind; Layer-5 archived configuration is read without
compiled or generation metadata. Backend guard-profile successor `replace` and
`remove` were added because it previously accepted only `add`.

Node: 27 passed. Focused Python before the final three cases: 130 passed.
Full V3 gate result is in `WORKING_CONTEXT.md`. C-08: one `mutmut run` selected
901 `routine_reaction_staging` mutants: 776 killed, 125 survived (68 message-only;
others include unchanged lines and no-op casts). New focused tests manually
killed changed-line mutants 98, 161 and 133; changed-line 459 and 531 were
removed as redundant. Other changed-line survivors were killed by the refreshed
tests. The backend edit errors retain exact quadruple tests; frontend wiring
uses focused Node behavior tests under P-14.

Live lab: only `heima-v3-i6e-homeassistant-1` on port 18824 was synced and
restarted. Admin websocket auth used the developer's temporary token file;
tokens were never printed. The served bundle returned HTTP 200 with I6g
inspector content. `lab_casa_physical.to_false` changed from `null` to `1`:
validation/preview had no errors, apply succeeded, and `objects/get` read back
`1`, including after restart. A lone `lab_motion` removal is blocked at
`/inputs/0/fact_type` because the Fusion still references it. Previewing Sensor
plus `lab_room_physical` Fusion removal together had no errors and `breaking`
impacts for room occupancy and both Reactions; no removal was applied.
`lab_entry_on` rename passed validate/preview/apply and was then restored.
All sensors and Reactions remain. The panel UI was not operated by the
websocket probe; Node form tests and served bundle cover its wiring.
Final bundle SHA-256 prefix in the lab: `0ea961ba000c3ca8`.
