"""CA4-159 exact Layer-0 event declarations from staged Actuator channels."""

from ..contracts.location import Location
from .actuator_staging import StagedActuatorInventory
from .producer_staging import EventProducerDeclaration


def actuator_event_declarations(
    actuators: StagedActuatorInventory,
) -> tuple[EventProducerDeclaration, ...]:
    """Declare each channel room once for manual-control and hold events."""
    rooms: set[Location] = set()
    for actuator in actuators.actuators:
        if not actuator.channels:
            continue
        if actuator.where.scope != "room":
            raise ValueError("Actuator event channel needs a room Location")
        rooms.add(actuator.where)
    declarations: list[EventProducerDeclaration] = []
    for where in sorted(rooms, key=lambda location: location.key):
        declarations.extend(
            (
                EventProducerDeclaration(
                    "actuator.manual_control", where, "layer0.manual_control_ingress"
                ),
                EventProducerDeclaration("manual_hold.lifecycle", where, "layer0.divergence_hold"),
                EventProducerDeclaration(
                    "actuator.target_lifecycle", where, "layer5.target_evidence"
                ),
                EventProducerDeclaration("actuator.apply_outcome", where, "layer5.apply_outcome"),
            )
        )
    return tuple(sorted(declarations, key=lambda event: (event.fact_type, event.where.key)))
