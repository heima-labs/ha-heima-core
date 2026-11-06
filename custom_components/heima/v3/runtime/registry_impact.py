"""Pure Layer-2 producer delta prepared before a composed generation commit."""

from dataclasses import dataclass
from typing import Literal

from ..contracts.fact_state import FactIdentityKey, state_identity_key
from .producer_staging import StaticStateClaim
from .registry_candidate import RegistryCandidate

type ProducerKind = Literal["sensor", "fusion", "core"]
type ProducerId = tuple[ProducerKind, str]


@dataclass(frozen=True, slots=True)
class Layer2ProducerImpact:
    directly_impacted: frozenset[ProducerId]
    impacted_fusions: frozenset[str]
    impacted_state_keys: frozenset[FactIdentityKey]
    force_rewrite_keys: frozenset[FactIdentityKey]
    terminal_unavailable_keys: frozenset[FactIdentityKey]
    changed_actuators: frozenset[str]
    emit_initial_unavailable_presence: bool


@dataclass(frozen=True, slots=True)
class Layer2CutoverPlan:
    previous_cycle_declarations: tuple[FactIdentityKey, ...]
    invalidated_previous_keys: frozenset[FactIdentityKey]
    reset_fusion_ids: frozenset[str]
    retain_fusion_ids: frozenset[str]
    cancel_old_fusion_ids: frozenset[str]
    force_rewrite_keys: frozenset[FactIdentityKey]
    terminal_unavailable_keys: frozenset[FactIdentityKey]
    emit_initial_unavailable_presence: bool
    changed_actuators: frozenset[str] = frozenset()


def _producers(
    candidate: RegistryCandidate | None,
) -> dict[ProducerId, tuple[FactIdentityKey, str]]:
    if candidate is None:
        return {}
    result: dict[ProducerId, tuple[FactIdentityKey, str]] = {}
    for sensor in candidate.sensors.sensors:
        result[("sensor", sensor.sensor_id)] = (
            state_identity_key(sensor.fact_type, sensor.where),
            candidate.sensors.semantic_fingerprints[sensor.sensor_id],
        )
    for rule in candidate.fusions.rules:
        result[("fusion", rule.fusion_id)] = (
            state_identity_key(rule.produces, rule.where),
            candidate.fusions.semantic_fingerprints[rule.fusion_id],
        )
    for record in candidate.core_household_records:
        result[("core", record.core_producer_id)] = (
            state_identity_key(*record.claim),
            record.signature.execution_fingerprint,
        )
    return result


def compare_layer2_candidates(
    active: RegistryCandidate | None, candidate: RegistryCandidate
) -> Layer2ProducerImpact:
    """Find direct/derived Layer-2 changes without committing or activating."""
    old = _producers(active)
    new = _producers(candidate)
    direct = frozenset(
        producer_id
        for producer_id in old.keys() | new.keys()
        if old.get(producer_id) != new.get(producer_id)
    )
    affected_keys = {
        record[0]
        for producer_id in direct
        for record in (old.get(producer_id), new.get(producer_id))
        if record is not None
    }
    impacted_fusions = {producer_id[1] for producer_id in direct if producer_id[0] == "fusion"}
    for fusion_id in candidate.fusions.evaluation_order:
        rule = candidate.fusions.by_id[fusion_id]
        if fusion_id in impacted_fusions or any(
            not ref.previous_cycle and state_identity_key(ref.fact_type, ref.where) in affected_keys
            for ref in rule.inputs
        ):
            impacted_fusions.add(fusion_id)
            affected_keys.add(state_identity_key(rule.produces, rule.where))
    impacted_ids: set[ProducerId] = set(direct)
    for fusion_id in impacted_fusions:
        impacted_ids.add(("fusion", fusion_id))
    retained = old.keys() & new.keys()
    force_rewrite = frozenset(
        new[producer_id][0]
        for producer_id in impacted_ids & retained
        if old[producer_id][0] == new[producer_id][0]
    )
    new_claims = frozenset(
        state_identity_key(claim.fact_type, claim.where)
        for claim in candidate.producers.state_claims
    )
    terminal = frozenset(
        state_identity_key(claim.fact_type, claim.where)
        for claim in (active.producers.state_claims if active is not None else ())
        if state_identity_key(claim.fact_type, claim.where) not in new_claims
    )
    old_actuators = active.actuators.semantic_fingerprints if active is not None else {}
    new_actuators = candidate.actuators.semantic_fingerprints
    changed_actuators = frozenset(
        actuator_id
        for actuator_id in old_actuators.keys() | new_actuators.keys()
        if old_actuators.get(actuator_id) != new_actuators.get(actuator_id)
    )
    return Layer2ProducerImpact(
        direct,
        frozenset(impacted_fusions),
        frozenset(affected_keys),
        force_rewrite,
        terminal,
        changed_actuators,
        candidate.person_producers.initial_unavailable_claim is not None,
    )


def plan_layer2_cutover(
    active: RegistryCandidate | None,
    candidate: RegistryCandidate,
    *,
    previous_state_claims: tuple[StaticStateClaim, ...] | None = None,
    candidate_state_claims: tuple[StaticStateClaim, ...] | None = None,
) -> Layer2CutoverPlan:
    """Prepare cycle-boundary actions; the committed lifecycle owner applies them."""
    impact = compare_layer2_candidates(active, candidate)
    old_claims = (
        previous_state_claims
        if previous_state_claims is not None
        else (active.producers.state_claims if active is not None else ())
    )
    new_claims = (
        candidate_state_claims
        if candidate_state_claims is not None
        else candidate.producers.state_claims
    )
    new_keys = frozenset(state_identity_key(claim.fact_type, claim.where) for claim in new_claims)
    terminal_keys = frozenset(
        key
        for claim in old_claims
        if (key := state_identity_key(claim.fact_type, claim.where)) not in new_keys
    )
    declarations = tuple(
        dict.fromkeys(
            state_identity_key(ref.fact_type, ref.where)
            for fusion_id in candidate.fusions.evaluation_order
            for ref in candidate.fusions.by_id[fusion_id].inputs
            if ref.previous_cycle
        )
    )
    old_declarations = (
        frozenset(
            state_identity_key(ref.fact_type, ref.where)
            for rule in active.fusions.rules
            for ref in rule.inputs
            if ref.previous_cycle
        )
        if active is not None
        else frozenset()
    )
    all_declarations = old_declarations | frozenset(declarations)
    new_fusion_ids = frozenset(candidate.fusions.by_id)
    old_fusion_ids = frozenset(active.fusions.by_id) if active is not None else frozenset()
    return Layer2CutoverPlan(
        declarations,
        impact.impacted_state_keys & all_declarations,
        impact.impacted_fusions & new_fusion_ids,
        new_fusion_ids - impact.impacted_fusions,
        (impact.impacted_fusions & old_fusion_ids) | (old_fusion_ids - new_fusion_ids),
        impact.force_rewrite_keys,
        terminal_keys,
        impact.emit_initial_unavailable_presence,
        impact.changed_actuators,
    )
