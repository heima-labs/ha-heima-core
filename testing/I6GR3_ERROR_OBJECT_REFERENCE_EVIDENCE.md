# I6g-r3 — staging error object reference in the panel (2026-11-14)

Scope: finding F1 of the developer's visual panel check (planned after I6g-r2). Planning HEAD
`8b41451b`. Implementation base `8c5a1263`. Implemented by Claude while Codex is unavailable.
Approved by the developer as a separate slice before I6f.

## Visual panel check (developer, lab 18824)

Admin and resident views, the seven object detail forms, Reaction rename, Reaction remove and
re-add (successor without authority or consent), guard-profile edit/remove, resident role
filtering and reload loss of staged edits passed. One finding:

- F1: removing Sensor `lab_motion` while Fusion `lab_room_physical` uses it showed
  "Il riferimento state_producer non esiste." at the top of the Sensor inspector. The rejection
  is correct (Layer 8 §6.2 immediate validation; backend error
  `(fusion_rule, lab_room_physical, /inputs/0/fact_type, unknown_reference,
  {reference_kind: state_producer})`, `fusion_staging.py`). The rendering dropped the error's
  object reference (Layer 8 §6.3, Layer 0 §4.7 / CA4-180) and showed the internal term
  `state_producer` (Layer 8 §12).

## Change

- `forms.js`: `foreignError(error, own)`; `fieldErrors` and `topErrors` take the shown object.
  An error of another object is never placed beside a field of this form and goes to its top.
- `panel.js`: `_errorOwner()` (draft or selected object), `_errorObject()` prefix
  `error_object` = "{kind} {id}:" for foreign errors and for every preview blocking error,
  `_errorText()` translates `params.reference_kind` through `reference_kind.<k>`. The local
  `required` error carries the draft object reference.
- Locales `en`/`it`: `error_object`, 13 `reference_kind.*` labels, reworded
  `staging_error.unknown_reference`. The consent-authority remove-first message is unchanged
  (decided only for that case, Layer 8 §6.3).
- No backend, HA command, entity or persisted schema change.

## Tests and gates

- Node 30 passed: new foreign-error placement test; existing pointer tests carry the object
  reference; resources test asserts a label for every backend `"reference_kind"` literal and
  every form object kind.
- `scripts/v3_gates.sh CA4-180`: pytest 5,413 passed; Ruff format/check, mypy (317 files),
  economy, diff check and CA4-180 coverage passed.
- Panel rendering of the prefix is not unit-tested (P-14: Node tests cover the pure helpers);
  the developer verified it on 18824 with the rebuilt bundle (SHA-256 prefix
  `eb127b1054e7af4f`): the F1 message names Fusion `lab_room_physical` and the translated
  reference kind; an own-field error shows no prefix.

## Lab 18824 repair

Another session had deleted `configuration.yaml`, the probe component, `.storage/person` and
`.storage/auth_provider.homeassistant` around 2026-11-14 00:21 and the mount source of
`custom_components/heima` had been recreated. Restored the lab `configuration.yaml` and
probe component from `tests/v3/live_ha`, synced the component, recreated the Person store
(`stefanoadmin`, `stefano` with their existing user ids); the developer recreated the
passwords with `hass --script auth`. Heima V3 restaged without errors.
