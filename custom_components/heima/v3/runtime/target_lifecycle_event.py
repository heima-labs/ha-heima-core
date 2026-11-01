"""Append admitted core-light target lifecycle phases to the ordered event batch."""

from hashlib import sha256
from typing import Literal

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import FactSource
from ..contracts.house_facts import build_house_fact
from ..contracts.instants import EvidenceInstant
from .actuator_staging import StagedActuatorInventory
from .event_cycle_ingress import EventCycleIngress
from .routine_apply import RoutineApplyStep

type TargetPhase = Literal["decision", "complete_observation", "closed"]
type TargetCloseReason = Literal["superseded_apply", "authority_revoked", "observation_break"]


def emit_target_lifecycle(
    step: RoutineApplyStep,
    phase: TargetPhase,
    *,
    actuators: StagedActuatorInventory,
    ingress: EventCycleIngress,
    correlation_id: str,
    when: EvidenceInstant,
    decision_kind: Literal["already_satisfied", "dispatched"] | None = None,
    linked_edge_id: str | None = None,
    close_reason: TargetCloseReason | None = None,
) -> None:
    """Copy scalar target evidence; no HA endpoint or service payload is retained."""
    if (phase == "decision") != (decision_kind is not None):
        raise ValueError("Target decision kind belongs only to decision phase")
    if (phase == "closed") != (close_reason is not None):
        raise ValueError("Target close reason belongs only to closed phase")
    if phase != "complete_observation" and linked_edge_id is not None:
        raise ValueError("Only a complete observation can link an edge")
    actuator = actuators.by_id[step.actuator_id]
    is_decision = phase == "decision"
    value = {
        "event_id": sha256(canonical_json_bytes([step.apply_step_id, phase])).hexdigest(),
        "phase": phase,
        "apply_step_id": step.apply_step_id,
        "reaction_id": step.reaction_id,
        "configuration_generation_id": step.configuration_generation_id,
        "reaction_activation_id": step.reaction_activation_id,
        "actuator_id": step.actuator_id,
        "controlled_channel": step.controlled_channel,
        "target_contract_id": "light_state_target_v1" if is_decision else None,
        "targeted_facets": ["power"] if is_decision else [],
        "expected_facets": dict(step.expected_facets) if is_decision else {},
        "matcher_id": "light_state_v1.power.eq.v1" if is_decision else None,
        "decision_kind": decision_kind,
        "linked_edge_id": linked_edge_id,
        "close_reason": close_reason,
    }
    fact = build_house_fact(
        fact_type="actuator.target_lifecycle",
        value=value,
        where=actuator.where,
        when=when,
        source=FactSource(
            "reaction",
            "layer5.target_evidence",
            configuration_fingerprint=step.configuration_generation_id,
            actor_type="heima",
            correlation_id=correlation_id,
        ),
        confidence=1,
    ).fact
    if not ingress.admit(fact):
        raise RuntimeError("Declared target lifecycle event was not admitted")
