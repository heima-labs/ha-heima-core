# CA4-219 Reaction groups — microtasks

Planning `3ec6aa0f`. Spec: Layer 5 §4.2 "Reaction catalog and display names", "Reaction groups";
Layer 8 §6.1 "Reaction groups (CA4-219)", §6.2 (`rename` payload), §16 "Reaction groups".
Review `docs/specs/v3/reviews/CA4-219.md` S1–S12. S3 (a hold blocks only its own Reaction) needs no
code: members are ordinary Reactions; existing hold tests cover it. Panel scenarios have Node tests,
which the CA4 coverage checker does not read: cite them in the commit message. Origin: the two kitchen vacancy power-off
Reactions at home (one per light, Layer 5 §7.0.4).

Already decided (do not re-open):
- `group_label: str | None` is Reaction catalog presentation metadata beside `display_name`, with the
  same text rules (trimmed, NFC, case-folded for comparison; empty or whitespace-only rejected; at
  most 64 characters) and excluded from every semantic fingerprint. The Layer 8 §6.2
  `expected_fingerprint` hashes the complete definition and includes it (planning `e201cb7b`).
- Group = the Reactions whose labels compare equal. No runtime rule reads it. Members stay
  independent Reactions.
- `rename` payload is exactly `{"display_name", "group_label"}`; it creates no configuration
  generation. A `replace` carries both.
- Group editing expands to ordinary `add`, `replace`, `remove`, `rename` edits in the session change
  set. Group immediate actions are one dialog, then one command per member, each reported.

## GRP-1 — backend `group_label` (Sol Medium)

- MT1 Archive and definition: the stored routine Reaction item accepts an optional `group_label`
  key, exactly as `display_name` (`runtime/routine_reaction_staging.py`, field set check near
  `:727-731`; absent = `None`, so existing home archives need no upgrade).
  `runtime/layer5_definition_json.py`: `_REACTION_FIELDS`, `encode_layer5_definition` (`:113`) and
  `decode_layer5_definition` (`:177`) carry `group_label`. `objects/get` returns it.
- MT2 Validation: a non-`None` `group_label` is a `str` (`invalid_type`) and passes
  `presentation_name_key(value, explicit=True, path="/group_label")` (`runtime/room_staging.py:33`).
  No uniqueness rule (many Reactions share a label).
- MT3 `rename`: `runtime/successor_change_set.py:254` requires the payload keys
  `{"display_name", "group_label"}`; the diff before-value (`:266-267`) carries both;
  `routine_reaction_staging.py` (`:749-759`, rename handling) applies both as metadata only: same
  configuration generation, authority, consent and jobs (CA4-188 path). A `replace` keeps the
  `group_label` of its payload.
- MT4 Panel edit helper: `frontend/src/forms.js::reactionRenameEdit` (`:351`) sends both fields
  (the current `group_label` when only the name changes). Keep the existing rename UI working.
- Tests: CA4-219/S4 (group rename keeps generations, modes and jobs), S7 (learner-origin Reaction
  joins a group by `rename`), S11 (empty, whitespace-only, 65 characters → error at
  `/group_label`), S12 (rename payload with a configuration field, or missing `group_label`, is
  rejected). Existing CA4-188 tests updated to the two-key payload.
- Gate: `bash scripts/v3_gates.sh CA4-219`; mutmut on the validation branch (C-08).

## GRP-2a — panel group entry and group actions (Luna High)

- MT1 Automations list (`frontend/src/panel.js::_renderAutomations`, `:1457`):
  Reactions with equal `group_label` (same comparison as the backend: trim, NFC, case-fold) show as
  one entry with the label, the member count and the group actions; it opens to list each member
  with its own state and actions (existing per-Reaction buttons, e.g. `promote` at `:1470`).
- MT2 Group immediate actions: one confirmation dialog listing every member and its consequence,
  then one command per member; the dialog reports each result (S10). Use only the immediate actions
  the panel already offers per Reaction.
- MT3 Join, leave, rename group: `rename` edits that change only `group_label` (one per member for
  a group rename).
- Tests (Node): grouping by normalized label; open/close; S4 group rename edits; S10 partial
  failure report.
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh`.

## GRP-2b — panel group form (split 2026-11-26 after SIZE stop)

Learner-origin backend prerequisites (`ConfiguredReaction.origin` persistence, `editable_fields`
of a learner-origin Reaction) have no consumer before proposal acceptance and stay in I9, as the
other learner-origin scenarios of CA4-201, CA4-203 and CA4-207. Today every Reaction is
admin-direct and `editable_fields=None` is correct. The panel applies the S7 rule generically
through `editable_fields` (Layer 8 §6.2), so I9 needs no panel change.

### GRP-2b1 — create a group, add and remove a member (Sol Medium)

- MT1 Create: in the new-Reaction form of an admin-direct descriptor whose configuration has a
  `bundle`, a "one Reaction per member" mode with a `group_label`. The bundle may then hold more
  members than `max_actuation_members`. Staging creates N `add` edits, one bundle member each, with
  the same other configuration and the `group_label`; `display_name` prefilled
  "<group_label> · <member Actuator label>", editable; `reaction_id` = `nextId(<base id>_<actuator_id>)`
  over existing Reaction ids and staged edits. Each edit is validated in turn; an error stays bound
  to its member's `reaction_id` (S1).
- MT2 Add member: in a group whose members share one descriptor and version, "add member" opens the
  ordinary new-Reaction form prefilled from the first member with `editable_fields=None`, with the
  `group_label`, an empty bundle member and no `reaction_id`; staging is one `add`. If no member
  qualifies, the action is not offered. Remove member: that Reaction's `remove` (S6).
- Tests (Node): S1, S6.
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh CA4-219`.

### GRP-2b2 — group form for common fields (Sol Medium)

- MT1 Group form for members of one descriptor and version: shows the common configuration fields
  of the members with an editable configuration; a field whose values differ shows "different
  values" (new key `group.different_values`, en/it); setting a field adds one `replace` per member
  for which the field is editable, with the same value (S2, S5). A member whose `editable_fields`
  does not include the field is read-only for it and gets no `replace` (S7, panel side). Members of
  different descriptors or versions: list only, no common fields (S8).
- MT2 Preview: each `replace` states per member that it returns to `notification_only` (S2); a
  staging error stays bound to its member's Reaction (S9, CA4-180).
- Tests (Node): S2, S5, S7 (fixture with a non-null `editable_fields`), S8, S9.
- Gate: `npm test`; `npm run build`; `bash scripts/v3_gates.sh CA4-219`.
