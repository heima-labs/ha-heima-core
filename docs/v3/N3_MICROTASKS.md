# I8 N3 — consent end to end: microtasks

Status: breakdown approved by the developer (2026-12-03). Not started. The Codex prompt for each
microtask is written at its start, after a fresh `v3-spec-check`: other additions land before N3,
so every line and commit reference below must be re-verified at that time.

Basis: planning `c0beecbf`, implementation `6314fe6e`. Plan entry: `DEVELOPMENT_PLAN.md` §I8,
item 5 (N3), including the N4a carry-over.

## Spec basis (verified 2026-12-03)

- `reaction.consent_request`: audience `consent_authorities`, family `governance`, severity
  `info`, delivered phases `opened` and `reissued` (`closed` clears), response owner
  `layer5.household_consent` with `grant` / `decline`. — L6 §4.2.
- `ConsentRequestOccurrence` and its `operation_id` (sha256 of
  `"reaction.consent.operation.v1:"` + RFC-8785 `[reaction_id, configuration_generation_id,
  authority_transition_id, phase, response_request_id]`); `response_request_id` is `None` exactly
  for `closed`. — L5 §6.0 "Household consent request notice".
- `opened` when a Reaction enters `authorized_awaiting_household_consent`; `closed` when that
  state ends, with `closed_reason` in `granted`, `declined`, `authorization_disabled`,
  `superseded`. On `opened` the owner declares a request to the response ingress with actions
  `grant` and `decline`, admitted actors `{"resident"}`, `expires_at=None`; it withdraws it when
  the request closes. — L5 §6.0; L0 §5.1.3.
- `grant` appends exactly the authority transition of `set_reaction_household_consent` against
  the opening authority transition as its precondition, with the ingress id as operation id.
  `decline` changes no authority and closes the request with `declined` for the whole household.
  A stale precondition, a removed resident or a closed request changes nothing. The actor is
  accepted only if its `actor_ref` is the stored `ha_user_id` of a `Person` currently in
  `HouseholdConsentAuthority`. — L5 §6.0; CA4-69.
- At each process start, for every Reaction still in `authorized_awaiting_household_consent`, the
  owner declares a fresh request and emits one `reissued` occurrence. Decline changes no
  authority, so this applies after a decline too (spec as written). — L5 §6.0; L6 §11; CA4-73 U1.
- `consent_authorities` is the recipients whose `ha_person_id` is in the current
  `HouseholdConsentAuthority`; an authority member without a recipient record is unreachable and
  triggers the fallback. — L6 §5.2, §7.3.
- Item tag source `[reaction_id, configuration_generation_id, authority_transition_id]`; tag
  `"heima:" + notification_kind + ":" + sha256(RFC-8785 tag source)[:32]`. Address
  `/heima/todo/request/<response_request_id>`. — L6 §7.4 (CA4-225), §7.2.
- Buttons: mobile action id `"HEIMA:" + response_request_id + ":" + action`, only on endpoints
  with `supports_actions`, never on the fallback. The `mobile_app_notification_action` listener
  passes request id, action and the event's HA user context to the ingress and does nothing
  else; an unknown prefix is ignored. — L6 §7.2, §7.3, §7.7.
- `closed` sends `clear_notification` on the item tag to every recipient that received the
  opening (after a restart, to every recipient of the audience) and dismisses the fallback
  `persistent_notification`. A closing phase retires an undelivered opening; a `reissued` phase
  retires an earlier undelivered phase of the same request. — L6 §7.4, §7.5, §9.3.
- Templates: translation keys, `en` and `it` resources, title at most 120 and message at most 600
  UTF-8 bytes, only closed context fields, the subject Location, effective names (L2 §2.7) and the
  descriptor's localized label. — L6 §8.1, §8.2.
- Context encoding: every occurrence field except those mapped to `where`/`when` becomes a
  context entry. — L6 §4.3 (CA4-226).

## Developer decisions (2026-12-03)

- D-N3-1. Breakdown N3a / N3b / N3c as below.
- D-N3-2. The fallback text for the `consent_authorities` audience is the residents text
  ("Heima has an undelivered message for residents"). Authority members are residents
  (L5 §7.1.1). Record it in `IMPLEMENTATION_DECISIONS.md` with N3a.

## Code facts (implementation `6314fe6e`; re-verify at start)

- `notification_item_tag(kind)` and `notification_item_address(kind)` take only the kind
  (`runtime/system_health_notification.py:54-63`). The N4b supersede logic compares tags by kind
  (`runtime/notification_delivery.py`, `rebuild_ready`, `_retire_earlier`,
  `_cancel_superseded_retries`). A per-item tag needs the record's tag source.
- `NotificationDelivery` names `SYSTEM_HEALTH` in `on_runtime_health`, `admit_pending`,
  `after_batch_committed` and `_deliver_memory`; pairs are keyed by `operation_id` only.
- The HA adapter hard-codes the `administrators` filter in `_deliver` and
  `family="attention"`, `audiences=["administrators"]` in `_fire_event`
  (`adapters/ha/system_health_notifications.py`).
- No production `ResponseIngress` exists. Only `adapters/ha/recovery_bootstrap.py` builds one,
  and it has no production caller. `ResponseIngress.__init__` requires the HA authentication port
  (`runtime/response_ingress.py:31`). N3 creates the one production instance; recovery wiring
  reuses it later.
- Authority transitions are written by `StartupRuntime._governance_write`
  (`runtime/startup_runtime.py:603`); the active composition changes at
  `runtime/startup_runtime.py:166`. The mode is derived by `projected_mode`
  (`runtime/reaction_authority.py:134-140`).
- `HouseholdConsentAuthority` stores `ha_person_id` values (`_resident_links`,
  `runtime/startup_runtime.py:591-601`; `read_consent_authority`,
  `storage/sqlite_reaction_governance.py:377`).
- Consumer: `routine.actuation_bundle` has `requires_household_consent=True`
  (`runtime/reaction_descriptors.py:38-42`).

## Open review items related to delivery (not N3 scope unless stated)

- Restart hypothesis (unverified): a cycle may commit a pair before `rebuild_ready` reads the
  outbox, and the record is delivered twice. Since `6314fe6e` the retry state is removed after an
  accepted delivery, so a later sequential `_deliver_record` of the same record delivers again
  (review G1, PLAUSIBLE).
- Review G2 (nit): unused default parameters of `read_ready_outbox` and the port, and an
  unreachable `operation_ids == ()` branch (P-13).

## Microtasks

Each microtask is at most five points and has its consumer in N3.

### N3a — consent notice delivered (no buttons)

1. Generic per-kind delivery core (N3 and N4a carry-over): pairs keyed by
   `(notification_kind, operation_id)`, kind taken from the pair; item tag and address derived
   per record from the registry (tag source from the fact context, address from the item ids),
   replacing the `if kind == ...` chains; audiences and family taken from the descriptor in the
   HA adapter; N4b supersede and retry cancellation compare the record's item tag, not its kind.
2. `reaction.consent_request` descriptor, core adapter (CA4-226 context encoding),
   `notification_key`, en/it templates within 120/600 bytes, checked by template tests.
3. `consent_authorities` resolution at delivery time; an authority member without a recipient
   record triggers the fallback; fallback text per D-N3-2.
4. Layer-5 producer: `opened` on entering `authorized_awaiting_household_consent` (promotion,
   consent revocation, authority change with `revoke_current_consent`); `closed` with
   `granted`, `authorization_disabled` or `superseded`. Production `ResponseIngress` with the HA
   authentication port; declare on `opened`, withdraw on `closed`.
5. A closing phase retires an undelivered opening of the same item, with a counter by kind and
   cause.

### N3b — answers from the phone

1. `data.actions` with `"HEIMA:" + response_request_id + ":" + action` on endpoints with
   `supports_actions`; never on the fallback.
2. `mobile_app_notification_action` listener in the HA adapter to `ResponseIngress.receive`
   with the event's HA user context; unknown prefixes ignored.
3. Owner `layer5.household_consent` `grant`: the same authority rule and transition as the panel
   `set_reaction_household_consent`, precondition the opening authority transition, ingress id as
   operation id.
4. `decline`: no authority change; `closed` with `declined`; withdraw the request.
5. Stale precondition, removed resident, closed request and ingress rejections change nothing
   and are counted as diagnostics.

### N3c — clearing and restart

1. On `closed`: `clear_notification` on the item tag to every recipient that received the
   opening (after a restart, every recipient of the audience) and dismissal of the fallback
   `persistent_notification`. Best effort; it never changes the item's state.
2. At process start: for every Reaction still in `authorized_awaiting_household_consent`, a fresh
   request declaration and one `reissued` occurrence; the tag replaces the earlier notification.
3. A `reissued` phase retires an earlier undelivered phase of the same request.
4. Counters for clears and reissues.

Acceptance for the whole of N3 (DEVELOPMENT_PLAN §I8 item 9): consent received on the phone at
home and answered from the phone, no runtime errors.
