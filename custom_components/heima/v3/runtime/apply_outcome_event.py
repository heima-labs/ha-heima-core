"""Record the terminal physical result of a dispatched core ApplyStep."""

from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import FactSource
from ..contracts.house_facts import build_house_fact
from ..contracts.instants import EvidenceInstant
from .actuator_staging import StagedActuatorInventory
from .event_cycle_ingress import EventCycleIngress
from .routine_apply import ApplyTerminalOutcome


def emit_apply_outcome(
    outcome: ApplyTerminalOutcome,
    *,
    actuators: StagedActuatorInventory,
    ingress: EventCycleIngress,
    correlation_id: str,
    when: EvidenceInstant,
) -> None:
    """Keep a bounded execution record separate from target attribution evidence."""
    step = outcome.step
    value = {
        "operation_id": sha256(
            canonical_json_bytes(["apply_outcome.v1", step.apply_step_id])
        ).hexdigest(),
        "apply_step_id": step.apply_step_id,
        "reaction_id": step.reaction_id,
        "configuration_generation_id": step.configuration_generation_id,
        "reaction_activation_id": step.reaction_activation_id,
        "snapshot_id": step.snapshot_id,
        "actuator_id": step.actuator_id,
        "controlled_channel": step.controlled_channel,
        "physical_outcome": outcome.physical_outcome,
        "reason": outcome.reason,
        "observation_revision": outcome.observation_revision,
        "call_outcome": outcome.call_outcome,
    }
    fact = build_house_fact(
        fact_type="actuator.apply_outcome",
        value=value,
        where=actuators.by_id[step.actuator_id].where,
        when=when,
        source=FactSource(
            "reaction",
            "layer5.apply_outcome",
            configuration_fingerprint=step.configuration_generation_id,
            actor_type="heima",
            correlation_id=correlation_id,
        ),
        confidence=1,
    ).fact
    if not ingress.admit(fact):
        raise RuntimeError("Declared ApplyStep outcome event was not admitted")
