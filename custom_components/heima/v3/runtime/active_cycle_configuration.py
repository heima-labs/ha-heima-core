"""Pure registration and queue membership for one staged active cycle."""

from dataclasses import dataclass
from hashlib import sha256

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_state import FactIdentityKey, state_identity_key
from ..contracts.fact_types import FactEmissionKind
from ..contracts.location import Location
from .actuator_channel_state_claims import actuator_channel_state_claims
from .actuator_staging import ActuatorDefinition
from .change_set_preview import ChangeSetPreview
from .fusion_staging import FusionRule
from .history_view_requirement_staging import EventBufferStream
from .layer5_invalidations import layer5_invalidations
from .producer_staging import StaticStateClaim
from .queue_loss import LossStreamBinding
from .reaction_decision_claims import reaction_decision_claims
from .read_binding_inventory import StagedReadBindingInventory
from .routine_decision import RoutinePlan, load_routine_plans
from .semantic_dag_staging import SemanticDAGNode
from .semantic_transition_event_declarations import casa_transition_event_declarations
from .sensor_staging import SensorDefinition


@dataclass(frozen=True, slots=True)
class ActiveCycleConfiguration:
    sensors: tuple[SensorDefinition, ...]
    actuators: tuple[ActuatorDefinition, ...]
    fusion_rules: tuple[FusionRule, ...]
    semantic_nodes: tuple[SemanticDAGNode, ...]
    channel_claims: tuple[StaticStateClaim, ...]
    initial_presence_claim: StaticStateClaim | None
    initial_casa_claim: StaticStateClaim | None
    event_streams: tuple[EventBufferStream, ...]
    routine_plans: tuple[RoutinePlan, ...]
    decision_claims: dict[str, StaticStateClaim]
    decision_keys: tuple[FactIdentityKey, ...]
    semantic_keys: tuple[FactIdentityKey, ...]
    layer2_keys: tuple[FactIdentityKey, ...]
    channel_binding_ids: tuple[str, ...]
    baseline_keys: tuple[FactIdentityKey, ...]
    inventory: StagedReadBindingInventory
    bindings: tuple[LossStreamBinding, ...]


def _stream_ref(kind: FactEmissionKind, fact_type: str, where: Location) -> str:
    return kind + "." + sha256(canonical_json_bytes([kind, fact_type, where.key])).hexdigest()


def terminal_loss_binding(key: FactIdentityKey) -> LossStreamBinding:
    """Resolve a former state stream from its identity alone (D-LS-6)."""
    return LossStreamBinding(
        _stream_ref("state", key.fact_type, key.where),
        "state",
        key.fact_type,
        key.where,
    )


def build_active_cycle_configuration(
    preview: ChangeSetPreview,
) -> ActiveCycleConfiguration:
    """Freeze exact state/event streams and baseline identities before HA activation."""
    sensors = preview.registry.sensors.sensors
    actuators = preview.registry.actuators.actuators
    invalidated = layer5_invalidations(preview.current_invalidated).reactions
    routine_plans = tuple(
        plan
        for plan in load_routine_plans(preview.records[3])
        if plan.reaction_id not in invalidated
    )
    staged_decision_claims = reaction_decision_claims(preview.records[3], invalidated)
    decision_claims = {
        plan.reaction_id: next(
            claim
            for claim in staged_decision_claims
            if claim.fact_type
            == "reaction.decision." + sha256(canonical_json_bytes([plan.reaction_id])).hexdigest()
        )
        for plan in routine_plans
    }
    decision_keys = tuple(
        state_identity_key(claim.fact_type, claim.where) for claim in staged_decision_claims
    )
    semantic_keys = tuple(
        state_identity_key(claim.fact_type, claim.where) for claim in preview.semantic.state_claims
    )
    layer2_keys = tuple(
        state_identity_key(claim.fact_type, claim.where)
        for claim in preview.registry.producers.state_claims
    )
    channel_claims = actuator_channel_state_claims(preview.registry.actuators)
    initial_presence_claim = preview.registry.person_producers.initial_unavailable_claim
    initial_casa_claim = preview.registry.fusions.initial_casa_unavailable_claim
    channel_binding_ids = tuple(
        "actuator:" + actuator.actuator_id + ":" + channel.controlled_channel
        for actuator in actuators
        for channel in actuator.channels
    )
    fusion_rules = preview.registry.fusions.rules
    semantic_nodes = tuple(
        node
        for node in preview.semantic.dag.ordered_nodes
        if node.output.fact_type == "occupancy" and node.output.where.scope in ("room", "casa")
    )
    baseline_keys = tuple(
        dict.fromkeys(
            [
                *(state_identity_key(sensor.fact_type, sensor.where) for sensor in sensors),
                *(state_identity_key(claim.fact_type, claim.where) for claim in channel_claims),
                *(
                    (
                        state_identity_key(
                            initial_presence_claim.fact_type,
                            initial_presence_claim.where,
                        ),
                    )
                    if initial_presence_claim is not None
                    else ()
                ),
                *(
                    (state_identity_key(initial_casa_claim.fact_type, initial_casa_claim.where),)
                    if initial_casa_claim is not None
                    else ()
                ),
                *(state_identity_key(rule.produces, rule.where) for rule in fusion_rules),
                *(
                    state_identity_key(node.output.fact_type, node.output.where)
                    for node in semantic_nodes
                ),
                *decision_keys,
            ]
        )
    )
    manual_streams = tuple(
        EventBufferStream("actuator.manual_control", actuator.where)
        for actuator in actuators
        if actuator.channels
    )
    hold_streams = tuple(
        EventBufferStream("manual_hold.lifecycle", where)
        for where in sorted(
            {actuator.where for actuator in actuators if actuator.channels},
            key=lambda location: location.key,
        )
    )
    target_streams = tuple(
        EventBufferStream("actuator.target_lifecycle", where)
        for where in sorted(
            {actuator.where for actuator in actuators if actuator.channels},
            key=lambda location: location.key,
        )
    )
    apply_streams = tuple(
        EventBufferStream("actuator.apply_outcome", where)
        for where in sorted(
            {actuator.where for actuator in actuators if actuator.channels},
            key=lambda location: location.key,
        )
    )
    event_streams = tuple(
        sorted(
            {
                *manual_streams,
                *hold_streams,
                *target_streams,
                *apply_streams,
                EventBufferStream("system.health", Location("casa")),
                EventBufferStream("configuration.reconciled", Location("casa")),
                *(
                    EventBufferStream(event.fact_type, event.where)
                    for event in casa_transition_event_declarations(
                        preview.semantic.transition_adapters
                    )
                ),
            },
            key=repr,
        )
    )
    inventory = StagedReadBindingInventory(
        preview.producers.manifest.composed_generation_id,
        tuple(sensor.sensor_input.read for sensor in sensors),
    )
    bindings = (
        *(
            LossStreamBinding(
                _stream_ref("state", sensor.fact_type, sensor.where),
                "state",
                sensor.fact_type,
                sensor.where,
            )
            for sensor in sensors
        ),
        *(
            LossStreamBinding(
                _stream_ref("state", claim.fact_type, claim.where),
                "state",
                claim.fact_type,
                claim.where,
            )
            for claim in channel_claims
        ),
        *(
            LossStreamBinding(
                _stream_ref("event", stream.fact_type, stream.where),
                "event",
                stream.fact_type,
                stream.where,
            )
            for stream in manual_streams
        ),
        *(
            LossStreamBinding(
                _stream_ref("event", stream.fact_type, stream.where),
                "event",
                stream.fact_type,
                stream.where,
            )
            for stream in hold_streams
        ),
        *(
            LossStreamBinding(
                _stream_ref("event", stream.fact_type, stream.where),
                "event",
                stream.fact_type,
                stream.where,
            )
            for stream in target_streams
        ),
        *(
            LossStreamBinding(
                _stream_ref("event", stream.fact_type, stream.where),
                "event",
                stream.fact_type,
                stream.where,
            )
            for stream in apply_streams
        ),
        LossStreamBinding(
            _stream_ref("event", "system.health", Location("casa")),
            "event",
            "system.health",
            Location("casa"),
        ),
        LossStreamBinding(
            _stream_ref("event", "configuration.reconciled", Location("casa")),
            "event",
            "configuration.reconciled",
            Location("casa"),
        ),
        *(
            LossStreamBinding(
                _stream_ref("state", rule.produces, rule.where),
                "state",
                rule.produces,
                rule.where,
            )
            for rule in fusion_rules
        ),
        *(
            (
                LossStreamBinding(
                    _stream_ref(
                        "state",
                        initial_presence_claim.fact_type,
                        initial_presence_claim.where,
                    ),
                    "state",
                    initial_presence_claim.fact_type,
                    initial_presence_claim.where,
                ),
            )
            if initial_presence_claim is not None
            else ()
        ),
        *(
            (
                LossStreamBinding(
                    _stream_ref("state", initial_casa_claim.fact_type, initial_casa_claim.where),
                    "state",
                    initial_casa_claim.fact_type,
                    initial_casa_claim.where,
                ),
            )
            if initial_casa_claim is not None
            else ()
        ),
        *(
            LossStreamBinding(
                _stream_ref("state", node.output.fact_type, node.output.where),
                "state",
                node.output.fact_type,
                node.output.where,
            )
            for node in semantic_nodes
        ),
        *(
            LossStreamBinding(
                _stream_ref(
                    "state",
                    decision_claims[plan.reaction_id].fact_type,
                    plan.subject,
                ),
                "state",
                decision_claims[plan.reaction_id].fact_type,
                plan.subject,
            )
            for plan in routine_plans
        ),
        *(
            LossStreamBinding(
                _stream_ref("event", event.fact_type, event.where),
                "event",
                event.fact_type,
                event.where,
            )
            for event in casa_transition_event_declarations(preview.semantic.transition_adapters)
        ),
    )
    return ActiveCycleConfiguration(
        sensors,
        actuators,
        fusion_rules,
        semantic_nodes,
        channel_claims,
        initial_presence_claim,
        initial_casa_claim,
        event_streams,
        routine_plans,
        decision_claims,
        decision_keys,
        semantic_keys,
        layer2_keys,
        channel_binding_ids,
        baseline_keys,
        inventory,
        bindings,
    )
