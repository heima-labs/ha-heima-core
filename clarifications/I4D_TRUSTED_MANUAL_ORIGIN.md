# I4d: trusted manual origin from Home Assistant — closed for I4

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

## Approved resolution for I4 (2026-10-31)

Layer 0 §6/§6.2 activates a divergence hold after a qualifying differing edge
from a confirmed Heima target **independent of origin**. I4d uses
`HoldOrigin="unknown"` and `HoldOriginProof="none"` for every non-Heima change.
It implements detection, fixed-duration release, restart/observation-break
rules and the frozen admission view without inferring manual origin from HA
context. It emits no `actuator.manual_control` event. The two deferred I2b
manual-forwarding mutants remain deferred until a manual ingress exists.

The trusted HA manual-origin rule remains open for learning and correction
evidence before I5; planning CA4-171 (`1ed62adc`) owns that decision. This
clarification closes only the I4 hold path and makes no Layer 0 spec change.
