"""CA4-159 event claim guard wired to order, buffer and delivery."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSource
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from custom_components.heima.v3.runtime.event_cycle_ingress import EventCycleIngress
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_producers import (
    InactiveProducerGeneration,
    prepare_state_producer_generation,
)

NOW = format_instant(datetime(2026, 10, 26, tzinfo=UTC))
LATER = format_instant(datetime(2026, 10, 26, tzinfo=UTC) + timedelta(microseconds=1))
EARLIER = format_instant(datetime(2026, 10, 26, tzinfo=UTC) - timedelta(microseconds=1))
ROOM = Location("room", room_id="kitchen")
OTHER = Location("room", room_id="bedroom")
STREAM = EventBufferStream("actuator.manual_control", ROOM)
OWNER = "layer0.manual_control_ingress"
SOURCE = FactSource("sensor", "sensor.a", None, None, None, "heima", "origin")


def _composition():
    return compose_fact_producers(
        type_claims=(),
        state_claims=(),
        event_declarations=(EventProducerDeclaration(STREAM.fact_type, ROOM, OWNER),),
        room_ids=frozenset(("kitchen", "bedroom")),
        zone_ids=frozenset(),
    )


def _setup(*, deliver=None):
    composition = _composition()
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
    active = {"value": generation}
    coordinator = StateAcceptanceCoordinator(lambda: active["value"], lambda _: None)
    cycle = coordinator.begin_cycle(NOW, "origin")
    diagnostics = ProducerDiagnosticLedger()
    claims = EventClaimAdmission(composition, diagnostics)
    buffer = EventOccurrenceBuffer({STREAM: Window(900)})
    delivered = []
    port = EventCycleIngress(
        cycle=cycle,
        coordinator=coordinator,
        claims=claims,
        buffer=buffer,
        producer_id=OWNER,
        deliver=delivered.append if deliver is None else deliver,
    )
    return port, coordinator, cycle, active, buffer, delivered, diagnostics


def _fact(*, where=ROOM, when=NOW):
    return build_house_fact(
        fact_type="actuator.manual_control",
        value=True,
        where=where,
        when=when,
        source=SOURCE,
        confidence=1,
    ).fact


def test_valid_repeated_events_share_order_and_reach_buffer_and_delivery():
    port, _, _, _, buffer, delivered, diagnostics = _setup()
    fact = _fact()
    assert port.admit(fact)
    assert port.admit(fact)
    assert tuple(item.candidate.order for item in delivered) == (
        AppendOrder(1, 1),
        AppendOrder(1, 2),
    )
    assert buffer.records(STREAM) == tuple(delivered)
    assert diagnostics.snapshot() == {}


def test_event_edge_instant_before_barrier_is_preserved_in_order():
    port, _, _, _, buffer, delivered, _ = _setup()
    assert port.admit(_fact(when=EARLIER))
    assert port.admit(_fact(when=EARLIER))
    assert port.admit(_fact(when=NOW))
    assert [item.fact.when for item in delivered] == [EARLIER, EARLIER, NOW]
    assert buffer.records(STREAM) == tuple(delivered)
    with pytest.raises(ValueError, match="instant"):
        port.admit(_fact(when=EARLIER))


def test_undeclared_event_rejected_before_order_or_delivery():
    port, _, _, _, buffer, delivered, diagnostics = _setup()
    assert not port.admit(_fact(where=OTHER))
    assert port.admit(_fact())
    assert delivered[0].candidate.order == AppendOrder(1, 1)
    assert buffer.records(STREAM) == tuple(delivered)
    assert diagnostics.snapshot()[(OWNER, "event_claim_violation")].count == 1


def test_stale_generation_and_wrong_cycle_instant_reject():
    port, _, _, active, buffer, delivered, diagnostics = _setup()
    with pytest.raises(ValueError, match="cycle interval"):
        port.admit(_fact(when=LATER))
    active["value"] = None
    with pytest.raises(InactiveProducerGeneration):
        port.admit(_fact())
    with pytest.raises(InactiveProducerGeneration):
        port.admit(_fact(where=OTHER))
    assert buffer.records(STREAM) == ()
    assert delivered == []
    assert diagnostics.snapshot() == {}


def test_delivery_failure_blocks_port_after_buffer_handoff():
    def fail(_):
        raise RuntimeError("queue failed")

    port, _, _, _, buffer, _, _ = _setup(deliver=fail)
    with pytest.raises(RuntimeError, match="queue failed"):
        port.admit(_fact())
    assert len(buffer.records(STREAM)) == 1
    with pytest.raises(RuntimeError, match="blocked"):
        port.admit(_fact())


def test_claim_gate_must_use_cycle_composition_identity():
    _, coordinator, cycle, _, buffer, _, _ = _setup()
    with pytest.raises(ValueError, match="inventory differs"):
        EventCycleIngress(
            cycle=cycle,
            coordinator=coordinator,
            claims=EventClaimAdmission(_composition(), ProducerDiagnosticLedger()),
            buffer=buffer,
            producer_id=OWNER,
            deliver=lambda _: None,
        )


def test_missing_buffer_stream_blocks_before_consuming_order():
    valid, coordinator, cycle, _, _, delivered, _ = _setup()
    missing = EventCycleIngress(
        cycle=cycle,
        coordinator=coordinator,
        claims=EventClaimAdmission(cycle.generation.composition, ProducerDiagnosticLedger()),
        buffer=EventOccurrenceBuffer({}),
        producer_id=OWNER,
        deliver=delivered.append,
    )
    with pytest.raises(KeyError):
        missing.admit(_fact())
    with pytest.raises(RuntimeError, match="blocked"):
        missing.admit(_fact())
    assert valid.admit(_fact())
    assert delivered[0].candidate.order == AppendOrder(1, 1)


@settings(max_examples=20, derandomize=True)
@given(st.integers(min_value=1, max_value=20))
def test_property_repeated_events_preserve_one_order_per_occurrence(count):
    port, _, _, _, buffer, delivered, _ = _setup()
    for _ in range(count):
        assert port.admit(_fact())
    assert len(buffer.records(STREAM)) == count
    assert tuple(item.candidate.order.ordinal for item in delivered) == tuple(range(1, count + 1))
