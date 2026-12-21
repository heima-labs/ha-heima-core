"""Verified manual-control materialization and producer-owned edge deduplication."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import UserActor, control_actor_for_source
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    CanonicalChannelObservation,
    VerifiedObservationOrigin,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from custom_components.heima.v3.runtime.event_cycle_ingress import EventCycleIngress
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.manual_control_edge_bridge import (
    emit_manual_control_from_observation,
)
from custom_components.heima.v3.runtime.manual_control_event import (
    ManualControlEventProducer,
    VerifiedManualControlEdge,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import prepare_state_producer_generation
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from tests.v3.support.room_builders import stage_test_rooms

NOW = format_instant(datetime(2026, 10, 26, tzinfo=UTC))
ROOM = Location("room", room_id="living")
STREAM = EventBufferStream("actuator.manual_control", ROOM)
OWNER = "layer0.manual_control_ingress"


def _stage():
    rooms = stage_test_rooms((Room("living", "living", "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    topology = stage_topology((), rooms=rooms)
    actuator = ActuatorDefinition(
        "lamp",
        "light.lamp",
        ROOM,
        channels=(ActuatorChannel("on_off", "light", "light_state_v1", "ha_light_v1"),),
    )
    return stage_actuators(
        (actuator,),
        rooms=rooms,
        zones=zones,
        topology=topology,
        ha_entity_names={"light.lamp": "Lamp"},
        core_bindings=(
            CoreChannelBinding(
                "light", "light_state_v1", "ha_light_v1", frozenset({"light"}), True
            ),
        ),
    )


def _producer():
    composition = compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(EventProducerDeclaration(STREAM.fact_type, ROOM, OWNER),),
        room_ids=frozenset({"living"}),
        zone_ids=frozenset(),
    )
    manifest = ComposedGenerationManifest(
        "g1",
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        NOW,
    )
    generation = prepare_state_producer_generation(manifest, composition, ())
    coordinator = StateAcceptanceCoordinator(lambda: generation, lambda _: None)
    cycle = coordinator.begin_cycle(NOW, "origin")
    delivered = []
    buffer = EventOccurrenceBuffer({STREAM: Window(900)})
    ingress = EventCycleIngress(
        cycle=cycle,
        coordinator=coordinator,
        claims=EventClaimAdmission(composition, ProducerDiagnosticLedger()),
        buffer=buffer,
        producer_id=OWNER,
        deliver=delivered.append,
    )
    return ManualControlEventProducer(_stage(), ingress), delivered, buffer, coordinator, cycle


def _edge(
    edge_id="edge-1",
    *,
    actor_type="user",
    actor=UserActor("resident", False),
    actuator_id="lamp",
    channel="on_off",
    correlation_id="origin",
):
    return VerifiedManualControlEdge(
        actuator_id, channel, edge_id, NOW, correlation_id, actor_type, actor
    )


def test_authenticated_edge_has_exact_redacted_event_and_single_append():
    producer, delivered, buffer, _, _ = _producer()
    assert producer.emit_verified(_edge())
    assert not producer.emit_verified(_edge())
    assert len(delivered) == 1
    fact = delivered[0].fact
    assert dict(fact.value) == {
        "actuator_id": "lamp",
        "controlled_channel": "on_off",
        "control_edge_id": "edge-1",
    }
    assert fact.where == ROOM and fact.when == NOW
    assert fact.how.source.kind == "user_response"
    assert fact.how.source.source_id == "lamp"
    assert fact.how.source.source_type == "actuator_control"
    assert control_actor_for_source(fact.how.source) == "resident"
    assert buffer.records(STREAM) == tuple(delivered)


def test_physical_edge_has_no_user_actor_and_distinct_id_remains_distinct_event():
    producer, delivered, _, _, _ = _producer()
    assert producer.emit_verified(_edge("physical-1", actor_type="physical", actor=None))
    assert producer.emit_verified(_edge("physical-2", actor_type="physical", actor=None))
    assert len(delivered) == 2
    assert all(control_actor_for_source(item.fact.how.source) == "physical" for item in delivered)


def test_conflicting_retry_is_contract_violation_without_new_order():
    producer, delivered, _, _, _ = _producer()
    assert producer.emit_verified(_edge())
    with pytest.raises(ValueError, match="conflicting event content"):
        producer.emit_verified(_edge(correlation_id="other"))
    assert len(delivered) == 1


@pytest.mark.parametrize(
    ("edge", "message"),
    [
        (_edge(actuator_id="unknown"), "registered Actuator channel"),
        (_edge(channel="other"), "registered Actuator channel"),
    ],
)
def test_unregistered_channel_rejected_before_append(edge, message):
    producer, delivered, _, _, _ = _producer()
    with pytest.raises(ValueError, match=message):
        producer.emit_verified(edge)
    assert delivered == []


@pytest.mark.parametrize(
    ("actor_type", "actor"),
    [("user", None), ("physical", UserActor("resident", False)), ("service", None)],
)
def test_unverified_actor_shape_cannot_construct_edge(actor_type, actor):
    with pytest.raises(ValueError):
        _edge(actor_type=actor_type, actor=actor)


def test_empty_edge_identity_is_rejected_before_admission():
    with pytest.raises(ValueError, match="nonempty identifiers"):
        _edge("")


def test_duplicate_retry_after_cycle_end_is_rejected_by_generation_fence():
    producer, delivered, _, coordinator, cycle = _producer()
    assert producer.emit_verified(_edge())
    coordinator.end_cycle(cycle)
    with pytest.raises(RuntimeError, match="No evaluation cycle"):
        producer.emit_verified(_edge())
    assert len(delivered) == 1


def _normalized_edge(origin="manual", proof="direct_authenticated_command"):
    normalizer = ActuatorObservationEdgeNormalizer()
    verified = VerifiedObservationOrigin(origin, proof)
    assert (
        normalizer.observe(
            CanonicalChannelObservation("lamp", "on_off", (("power", "false"),), NOW),
            verified,
        )
        is None
    )
    edge = normalizer.observe(
        CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), NOW),
        verified,
    )
    assert edge is not None
    return edge


def test_normalized_manual_edge_keeps_join_id_in_redacted_event():
    producer, delivered, _, _, _ = _producer()
    edge = _normalized_edge()
    assert emit_manual_control_from_observation(
        edge, user_actor=UserActor("resident", False), correlation_id="origin", producer=producer
    )
    assert not emit_manual_control_from_observation(
        edge, user_actor=UserActor("resident", False), correlation_id="origin", producer=producer
    )
    assert len(delivered) == 1
    assert delivered[0].fact.value["control_edge_id"] == edge.edge_id
    assert delivered[0].fact.when == edge.when
    assert control_actor_for_source(delivered[0].fact.how.source) == "resident"


def test_normalized_physical_edge_emits_without_user_actor():
    producer, delivered, _, _, _ = _producer()
    edge = _normalized_edge("manual", "approved_physical_control")
    assert emit_manual_control_from_observation(
        edge, user_actor=None, correlation_id="origin", producer=producer
    )
    assert control_actor_for_source(delivered[0].fact.how.source) == "physical"


def test_external_or_unknown_change_does_not_emit_manual_event():
    producer, delivered, _, _, _ = _producer()
    for origin, proof in (("unknown", "none"), ("external_automation", "automation_execution")):
        assert not emit_manual_control_from_observation(
            _normalized_edge(origin, proof),
            user_actor=None,
            correlation_id="origin",
            producer=producer,
        )
    assert delivered == []


@pytest.mark.parametrize(
    ("proof", "actor"),
    [
        ("direct_authenticated_command", None),
        ("approved_physical_control", UserActor("resident", False)),
    ],
)
def test_manual_origin_requires_actor_matching_verified_proof(proof, actor):
    producer, delivered, _, _, _ = _producer()
    with pytest.raises(ValueError):
        emit_manual_control_from_observation(
            _normalized_edge("manual", proof),
            user_actor=actor,
            correlation_id="origin",
            producer=producer,
        )
    assert delivered == []


def test_manual_event_requires_changed_facets_even_for_handcrafted_edge():
    producer, delivered, _, _, _ = _producer()
    with pytest.raises(ValueError, match="physical facet change"):
        emit_manual_control_from_observation(
            replace(_normalized_edge(), changed_facets=()),
            user_actor=UserActor("resident", False),
            correlation_id="origin",
            producer=producer,
        )
    assert delivered == []


@settings(max_examples=24)
@given(
    st.sampled_from(
        (
            ("manual", "direct_authenticated_command", True),
            ("manual", "approved_physical_control", False),
            ("unknown", "none", False),
            ("external_automation", "automation_execution", False),
            ("external_integration", "integration_link", False),
            ("heima", "none", False),
        )
    )
)
def test_property_only_manual_origin_links_to_event_with_same_edge_id(case):
    origin, proof, authenticated = case
    actor = UserActor("guest", True) if authenticated else None
    producer, delivered, _, _, _ = _producer()
    edge = _normalized_edge(origin, proof)
    emitted = emit_manual_control_from_observation(
        edge,
        user_actor=actor,
        correlation_id="origin",
        producer=producer,
    )
    assert emitted == (origin == "manual")
    assert len(delivered) == int(emitted)
    if emitted:
        assert delivered[0].fact.value["control_edge_id"] == edge.edge_id
        assert delivered[0].fact.when == edge.when


@settings(max_examples=20)
@given(st.lists(st.integers(min_value=0, max_value=5), min_size=1, max_size=15))
def test_property_only_unique_edge_ids_append_even_when_payload_otherwise_matches(ids):
    producer, delivered, _, _, _ = _producer()
    for number in ids:
        producer.emit_verified(_edge(f"edge-{number}"))
    assert len(delivered) == len(set(ids))
    assert {item.fact.value["control_edge_id"] for item in delivered} == {
        f"edge-{number}" for number in ids
    }
