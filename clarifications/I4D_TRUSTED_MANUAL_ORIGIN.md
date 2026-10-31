# I4d: trusted manual origin from Home Assistant

## Contract and observed boundary

Layer 0 §§5.1.1 and 5.1.1.1 permit `actuator.manual_control` and a `manual`
hold origin only for a matched **direct authenticated device command** or a
core-approved physical-control adapter. They explicitly reject a propagated HA
user context, automation, integration, service event, unknown context, or bare
state change as that proof. An external or unknown changed edge can still be
observed, but cannot be called manual.

The isolated V3 lab runs Home Assistant 2026.6.3. Its installed code exposes:

- `Context(id, user_id, parent_id)` and `origin_event`; no authenticated-entry
  source or direct-command flag. `Context` accepts caller-supplied `user_id` and
  `parent_id`.
- The websocket `call_service` handler creates `Context(user_id=connection.user.id)`
  at the authenticated boundary, then passes it to `hass.services.async_call`.
- `ServiceRegistry.async_call` also accepts a caller-supplied `Context` from any
  integration and fires `call_service` with the same context plus domain,
  service and service data. The later HA `State` has only its context and state
  fields. `origin_event` identifies an event on that context, not its transport
  or the authentication boundary.

Matching a `call_service` event to a later state edge can establish a causal
service call. It cannot distinguish the direct websocket call from another
caller that supplies a root context with a user ID. Requiring `parent_id=None`
does not repair this: any caller can construct that context. The generic HA
event/state surfaces therefore cannot supply the spec's non-forgeable direct
authenticated-command proof. Heima's existing websocket connection does know
its authenticated user, but it sees only Heima commands, not generic HA device
commands. No core-approved physical-control adapter is staged.

## Decision needed

Which trusted ingress should cover ordinary HA manual device control? A
dedicated Heima authenticated command would prove only calls routed through
that new command; covering HA's generic controls needs a supported HA hook that
exposes authenticated entry provenance, or a spec-approved narrower trust rule.
Until the boundary is defined, I4d must keep manual attribution disabled.
I4e and I4f remain unstarted because the approved slice order depends on I4d.
