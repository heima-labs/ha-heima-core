"""Exact channel-state identities from staged Actuator channels."""

from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from .actuator_staging import StagedActuatorInventory
from .producer_staging import StaticStateClaim


def actuator_channel_state_claims(
    actuators: StagedActuatorInventory,
) -> tuple[StaticStateClaim, ...]:
    """Declare one stable state stream per logical Actuator/channel pair.

    The full digest is SHA-256 of RFC-8785 JSON for the ordered pair
    ``[actuator_id, controlled_channel]``. A duplicate digest or exact claim
    rejects the candidate before any active generation is changed.
    """
    if type(actuators) is not StagedActuatorInventory:
        raise TypeError("Channel-state claims need staged Actuators")
    seen_digests: set[str] = set()
    claims: list[StaticStateClaim] = []
    for actuator in actuators.actuators:
        for channel in actuator.channels:
            digest = sha256(
                canonical_json_bytes([actuator.actuator_id, channel.controlled_channel])
            ).hexdigest()
            if digest in seen_digests:
                raise ValueError("Duplicate Actuator channel-state digest")
            fact_type = f"actuator.channel_state.{digest}"
            seen_digests.add(digest)
            claims.append(StaticStateClaim(fact_type, actuator.where, "layer0.channel_observation"))
    return tuple(sorted(claims, key=lambda claim: (claim.fact_type, claim.where.key)))
