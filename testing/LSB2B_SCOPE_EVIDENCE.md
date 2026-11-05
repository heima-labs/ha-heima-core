# LSb-2b scope evidence (2026-11-05)

No implementation code was changed and no tests or gates were run. This is a
scope stop under `AGENTS.md` item 7, not a specification question.

## Measured behaviors

1. At a composition swap, emit one terminal `available=False` state fact for
   each removed or relocated Sensor, Fusion, Actuator channel or state resolver
   claim. The fact uses the removed producer's `FactSource` and predecessor
   execution fingerprint (Layer 2 §2.5, CA4-186).
2. At startup, compare latest durable state records with the active generation's
   claims and emit terminals for records that are available and unowned. Preserve
   the record's source except for the cycle correlation id; an already unavailable
   latest record suppresses repetition (Layer 0 §4.7, CA4-187).
3. Preserve the durable loss-stream bijection when a producer moves to a new
   location and after a restart. This requires resolving both retained and new
   stream references against durable bindings, not merely registering one more
   binding.

## Reproduction and code paths

- `runtime/active_cycle_configuration.py` builds a Sensor `stream_ref` from
  `sensor_id` alone. A Sensor with the same id at another location thus gets the
  same ref for a different kind/WHAT/WHERE stream.
- `runtime/fact_retry_queue.py:reconfigure` validates the union of old and new
  bindings. `runtime/queue_loss.py:validate_loss_stream_bindings` rejects that
  union with `ValueError: Loss reference names different streams`. A direct
  old/new configuration probe for Sensor `motion` moving from living to kitchen
  produced this error.
- `storage/sqlite_queue_loss.py:LossBindingWrite` durably enforces the same
  bijection (`stream_ref` primary key and unique kind/WHAT/WHERE). A ref derived
  differently for the new location must be reused on restart; otherwise the
  existing durable row conflicts. The current configuration builder does not
  read that row.
- `runtime/registry_impact.py` currently enumerates Sensor, Fusion and core
  producer keys for terminals, but omits removed Actuator channel claims. This
  belongs to behavior 1.
- `storage/queued_fact_codec.py:decode_queued_fact` requires a decoder for the
  fact value. A removed producer may have no active decoder, so behavior 2
  needs a latest-record projection that reads key, availability and source from
  the canonical envelope without relying on that decoder.

## Resume scope

Approve the three-behavior slice, then implement and test CA4-186 and CA4-187
through the active-cycle owner and the durable binding/record readers. Run the
full V3 gates and applicable mutation checks before a signed commit. No CA4
decision is requested; the owning specs are clear.
