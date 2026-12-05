"""Publish complete fixed-duration hold transitions into the ordered event batch."""

from ..contracts.fact_sources import FactSource
from ..contracts.house_facts import build_house_fact
from .actuator_staging import StagedActuatorInventory
from .divergence_hold import HoldTransition, facet_fingerprint
from .event_claim_admission import ProducerDiagnosticLedger
from .event_cycle_ingress import EventCycleIngress


def emit_hold_transition(
    transition: HoldTransition,
    *,
    actuators: StagedActuatorInventory,
    ingress: EventCycleIngress,
    diagnostics: ProducerDiagnosticLedger,
    correlation_id: str,
    actuator_generation_fingerprint: str,
) -> bool:
    """Copy bounded scalar projections; the ingress owns order and durability."""
    target = transition.target
    actuator = actuators.by_id[target.actuator_id]
    expected = dict(target.expected_facets)
    observed = dict(transition.observed_facets)
    facets = sorted(expected)
    terminal = transition.event in ("converged", "expired", "invalidated")
    value = {
        "operation_id": transition.operation_id,
        "hold_id": transition.entry.hold_id,
        "actuator_id": target.actuator_id,
        "controlled_channel": target.controlled_channel,
        "divergent_facets": [] if terminal else list(transition.entry.divergent_facets),
        "event": transition.event,
        "release_reason": None,
        "invalidation_reason": transition.invalidation_reason,
        "scope": "channel",
        "release_mode": "fixed_duration",
        "expires_at": transition.entry.expires_at,
        "reaction_id": target.reaction_id,
        "reaction_generation_id": target.reaction_generation_id,
        "reaction_activation_id": target.reaction_activation_id,
        "anchor_step_id": None,
        "anchor_target_fingerprint": target.target_fingerprint,
        "origin": transition.origin,
        "origin_evidence": transition.origin_proof,
        "manual_actor": transition.manual_actor,
        "observation_context": (
            "after_observation_break"
            if transition.invalidation_reason == "observation_lost"
            else "normal"
        ),
        "expected_values": expected,
        "observed_values": observed,
        "expectation_reaction_ids": {name: target.reaction_id for name in facets},
        "expectation_generation_ids": {name: target.reaction_generation_id for name in facets},
        "expectation_activation_ids": {name: target.reaction_activation_id for name in facets},
        "expectation_target_fingerprints": {name: target.target_fingerprint for name in facets},
        "expectation_step_ids": {},
        "expected_fingerprint": facet_fingerprint(expected),
        "observed_fingerprint": facet_fingerprint(observed),
    }
    source = FactSource(
        "system" if transition.event == "expired" else "analyzer",
        "layer0.divergence_hold",
        configuration_fingerprint=actuator_generation_fingerprint,
        actor_type="scheduler" if transition.event == "expired" else "heima",
        correlation_id=correlation_id,
    )
    try:
        fact = build_house_fact(
            fact_type="manual_hold.lifecycle",
            value=value,
            where=actuator.where,
            when=transition.observed_at,
            source=source,
            confidence=1,
        ).fact
    except ValueError, TypeError:
        diagnostics.record(
            producer_id="layer0.divergence_hold",
            code="hold_audit_construction_failed",
            offending_ref=transition.entry.hold_id,
            when=transition.observed_at,
        )
        return False
    if not ingress.admit(fact):
        return False
    return True
