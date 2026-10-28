"""Actuator state/manual event handoff through one ordered loss-free batch."""

import sqlite3
from functools import partial

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint, UserActor
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.actuator_channel_state_claims import (
    actuator_channel_state_claims,
)
from custom_components.heima.v3.runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from custom_components.heima.v3.runtime.actuator_observation_cycle_owner import (
    ActuatorObservationCycleOwner,
)
from custom_components.heima.v3.runtime.actuator_observation_edge import (
    ActuatorObservationEdgeNormalizer,
    CanonicalChannelObservation,
    NormalizedActuatorObservationEdge,
    VerifiedObservationOrigin,
)
from custom_components.heima.v3.runtime.actuator_staging import (
    ActuatorChannel,
    ActuatorDefinition,
    CoreChannelBinding,
    stage_actuators,
)
from custom_components.heima.v3.runtime.clock import CycleClock
from custom_components.heima.v3.runtime.cycle_runner import Layer01CycleRunner
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from custom_components.heima.v3.runtime.fact_retry_queue import FactRetryQueue
from custom_components.heima.v3.runtime.history_view_requirement_staging import EventBufferStream
from custom_components.heima.v3.runtime.in_process_continuity import InProcessContinuity
from custom_components.heima.v3.runtime.previous_cycle import PreviousCycleOwner
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.queue_loss import (
    GLOBAL_LOSS_RESERVE_BYTES,
    LossStreamBinding,
)
from custom_components.heima.v3.runtime.room_staging import Room, stage_rooms
from custom_components.heima.v3.runtime.state_acceptance import (
    AppendOrder,
    StateAcceptanceCoordinator,
)
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    prepare_state_producer_generation,
)
from custom_components.heima.v3.runtime.timing import AtJobScheduler
from custom_components.heima.v3.runtime.timing_clock import ClockSample, TimingClock
from custom_components.heima.v3.runtime.topology_staging import stage_topology
from custom_components.heima.v3.runtime.zone_staging import stage_zones
from custom_components.heima.v3.storage.accounting_inventory import AccountingInventory
from custom_components.heima.v3.storage.loss_free_cycle_owner import LossFreeCycleOwner
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_transactions import SQLiteTransactionWriter
from custom_components.heima.v3.storage.writer_host import SQLiteWriterHost

FLOOR = EvidenceInstant("2026-10-27T12:00:00.000000+00:00")
EDGE_WHEN = EvidenceInstant("2026-10-27T12:00:00.500000+00:00")
BARRIER = EvidenceInstant("2026-10-27T12:00:01.000000+00:00")
DONE = EvidenceInstant("2026-10-27T12:00:01.000001+00:00")
ROOM = Location("room", room_id="living")
EVENT_STREAM = EventBufferStream("actuator.manual_control", ROOM)


class _Source:
    def sample(self):
        return ClockSample(BARRIER, 1_000_000_000)


class _Timer:
    def call_later(self, seconds, callback):
        raise AssertionError("no scheduler job expected")


def _setup(path, *, declare_event=True, host_sink=None):
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
    rooms = stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    actuators = stage_actuators(
        (
            ActuatorDefinition(
                "lamp",
                "light.lamp",
                ROOM,
                channels=(ActuatorChannel("on_off", "binary", "binary_state_v1", "ha_binary_v1"),),
            ),
        ),
        rooms=rooms,
        zones=zones,
        topology=stage_topology((), rooms=rooms),
        ha_entity_names={"light.lamp": "Lamp"},
        core_bindings=(
            CoreChannelBinding(
                "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
            ),
        ),
    )
    (claim,) = actuator_channel_state_claims(actuators)
    composition = compose_fact_producers(
        type_claims=(
            FactTypeClaim("actuator.channel_state.*", "layer0.channel_observation", "state"),
        ),
        state_claims=(claim,),
        event_declarations=(
            (
                EventProducerDeclaration(
                    EVENT_STREAM.fact_type, ROOM, "layer0.manual_control_ingress"
                ),
            )
            if declare_event
            else ()
        ),
        room_ids=frozenset({"living"}),
        zone_ids=frozenset(),
    )
    manifest = ComposedGenerationManifest(
        "g",
        None,
        tuple(
            LayerGenerationRef(layer, layer, layer + "-fp")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "impact",
        (),
        "system",
        FLOOR,
    )
    source = FactSourceFingerprint("system", "lamp", "channel_observation", "heima", None, None)
    generation = prepare_state_producer_generation(
        manifest, composition, (FixedStateProducerRegistration(claim, source),)
    )

    def reader():
        return generation

    coordinator = StateAcceptanceCoordinator(reader, lambda _: None, last_cycle_when=FLOOR)
    runner = Layer01CycleRunner(
        TimingClock(
            CycleClock(FLOOR), _Source(), AtJobScheduler(_Timer()), lambda _: None, lambda _: None
        ),
        coordinator,
        PreviousCycleOwner(()),
        lambda _: None,
    )
    lease = runner.begin("cycle")
    queue = FactRetryQueue(
        (
            LossStreamBinding("state.channel", "state", claim.fact_type, ROOM),
            LossStreamBinding("event.manual", "event", EVENT_STREAM.fact_type, ROOM),
        ),
        capacity_bytes=GLOBAL_LOSS_RESERVE_BYTES + 100_000,
    )
    host = SQLiteWriterHost(partial(SQLiteTransactionWriter, path, busy_timeout_ms=0))
    if host_sink is not None:
        host_sink.append(host)
    batch = LossFreeCycleOwner(
        queue, AccountingInventory(), host, run_id="run", cycle_id=lease.state.cycle_id
    )
    state_buffer = StateTransitionBuffer({state_identity_key(claim.fact_type, ROOM): Window(900)})
    event_buffer = EventOccurrenceBuffer({EVENT_STREAM: Window(900)})
    diagnostics = ProducerDiagnosticLedger()
    owner = ActuatorObservationCycleOwner(
        actuators=actuators,
        generation=generation,
        read_active=reader,
        coordinator=coordinator,
        lease=lease,
        batch=batch,
        state_buffer=state_buffer,
        event_claims=EventClaimAdmission(composition, diagnostics),
        event_buffer=event_buffer,
        continuity=InProcessContinuity((EVENT_STREAM,), generation_id="g"),
    )
    return owner, batch, queue, host, runner, lease, state_buffer, event_buffer, claim, diagnostics


def _edge(origin="manual", proof="direct_authenticated_command", *, edge_id="edge-1"):
    return NormalizedActuatorObservationEdge(
        "lamp",
        "on_off",
        edge_id,
        "epoch",
        1,
        (("power", "true"),),
        ("power",),
        EDGE_WHEN,
        origin,
        proof,
    )


@pytest.mark.asyncio
async def test_canonical_ingress_pairs_manual_change_after_barrier_baseline(tmp_path):
    owner, _, queue, host, runner, lease, states, events, claim, _ = _setup(
        tmp_path / "ingress.sqlite3"
    )
    normalizer = ActuatorObservationEdgeNormalizer()
    ingress = ActuatorObservationCycleIngress(normalizer, owner, owner._coordinator, lease)
    baseline = CanonicalChannelObservation("lamp", "on_off", (("power", "false"),), EDGE_WHEN)
    changed = CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), EDGE_WHEN)
    try:
        first = ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
        assert first is not None and first.fact.when == BARRIER
        assert ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none")) is None
        second = ingress.observe(
            changed,
            VerifiedObservationOrigin("manual", "direct_authenticated_command"),
            user_actor=UserActor("resident", False),
        )
        assert second is not None and second.fact.when == BARRIER
        assert second.fact.value["changed_facets"] == ("power",)
        (event,) = events.records(EVENT_STREAM)
        assert event.fact.when == second.fact.when
        assert event.fact.value["control_edge_id"] == second.fact.value["control_edge_id"]
        assert len(states.records(state_identity_key(claim.fact_type, ROOM))) == 2
        assert len(queue.pending_orders) == 3
        ingress.unavailable("lamp", "on_off")
        assert not normalizer.has_baseline("lamp", "on_off")
        recovered = ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
        assert recovered is not None and recovered.fact.value["origin"] == "initial"
        assert len(events.records(EVENT_STREAM)) == 1
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=12, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.lists(st.booleans(), min_size=1, max_size=8))
async def test_canonical_ingress_emits_only_adjacent_physical_changes(tmp_path, reports):
    owner, _, _, host, runner, lease, states, events, claim, _ = _setup(
        tmp_path / "property.sqlite3"
    )
    ingress = ActuatorObservationCycleIngress(
        ActuatorObservationEdgeNormalizer(), owner, owner._coordinator, lease
    )
    try:
        for value in reports:
            ingress.observe(
                CanonicalChannelObservation(
                    "lamp", "on_off", (("power", "true" if value else "false"),), EDGE_WHEN
                ),
                VerifiedObservationOrigin("unknown", "none"),
            )
        changed_count = sum(left != right for left, right in zip(reports, reports[1:]))
        assert len(states.records(state_identity_key(claim.fact_type, ROOM))) == 1 + changed_count
        assert events.records(EVENT_STREAM) == ()
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("case", "error"),
    [
        ("future", ValueError),
        ("unknown_channel", ValueError),
        ("missing_actor", ValueError),
        ("nonmanual_actor", ValueError),
        ("invalid_actor", TypeError),
    ],
)
async def test_canonical_ingress_rejects_invalid_report_and_blocks_cycle(tmp_path, case, error):
    owner, _, _, host, runner, lease, _, _, _, _ = _setup(tmp_path / f"{case}.sqlite3")
    ingress = ActuatorObservationCycleIngress(
        ActuatorObservationEdgeNormalizer(), owner, owner._coordinator, lease
    )
    baseline = CanonicalChannelObservation("lamp", "on_off", (("power", "false"),), EDGE_WHEN)
    changed = CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), EDGE_WHEN)
    try:
        if case != "unknown_channel":
            ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
        with pytest.raises(error):
            if case == "future":
                ingress.observe(
                    CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), DONE),
                    VerifiedObservationOrigin("unknown", "none"),
                )
            elif case == "unknown_channel":
                ingress.observe(
                    CanonicalChannelObservation(
                        "stranger", "on_off", (("power", "true"),), EDGE_WHEN
                    ),
                    VerifiedObservationOrigin("unknown", "none"),
                )
            else:
                ingress.observe(
                    changed,
                    VerifiedObservationOrigin(
                        "manual" if case == "missing_actor" else "unknown",
                        "direct_authenticated_command" if case == "missing_actor" else "none",
                    ),
                    user_actor=(
                        UserActor("resident", False)
                        if case == "nonmanual_actor"
                        else object()
                        if case == "invalid_actor"
                        else None
                    ),
                )
        assert ingress.blocked
        with pytest.raises(RuntimeError, match="blocked"):
            ingress.observe(baseline, VerifiedObservationOrigin("unknown", "none"))
    finally:
        runner.abort(lease)
        await host.aclose()


@pytest.mark.asyncio
async def test_manual_state_and_event_enter_one_ordered_durable_batch(tmp_path):
    path = tmp_path / "paired.sqlite3"
    owner, batch, queue, host, runner, lease, state_buffer, events, claim, _ = _setup(path)
    try:
        state = owner.changed(_edge(), user_actor=UserActor("resident", False))
        (event,) = events.records(EVENT_STREAM)
        assert state.order == AppendOrder(lease.state.cycle_id, 1)
        assert event.candidate.order == AppendOrder(lease.state.cycle_id, 2)
        assert state.fact.when == event.fact.when == EDGE_WHEN
        assert (
            state.fact.value["control_edge_id"] == event.fact.value["control_edge_id"] == "edge-1"
        )
        assert state_buffer.records(state_identity_key(claim.fact_type, ROOM)) == (state,)
        assert queue.pending_orders == (state.order, event.candidate.order)
        runner.capture_after_intake(lease)
        completed = runner.complete(lease, ())
        batch.seal(completed, completed_at=DONE)
        attempt = batch.dispatch()
        completion = await host.wait(attempt)
        assert completion.error is None
        batch.settle(attempt, completion)
        with sqlite3.connect(path) as connection:
            assert connection.execute(
                "SELECT ordinal, kind FROM cycle_facts_v1 ORDER BY ordinal"
            ).fetchall() == [(1, "state"), (2, "event")]
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_nonmanual_and_initial_forward_state_only_in_instant_order(tmp_path):
    owner, _, queue, host, runner, lease, _, events, _, _ = _setup(tmp_path / "state.sqlite3")
    try:
        first = owner.changed(_edge("unknown", "none"))
        initial = owner.initial(
            CanonicalChannelObservation("lamp", "on_off", (("power", "true"),), FLOOR)
        )
        assert first.fact.when == EDGE_WHEN
        assert first.fact.value["control_edge_id"] is None
        assert initial is not None and initial.fact.when == BARRIER
        assert queue.pending_orders == (first.order, initial.order)
        assert events.records(EVENT_STREAM) == ()
        runner.abort(lease)
    finally:
        await host.aclose()


@pytest.mark.asyncio
async def test_missing_manual_event_claim_rejects_owner_before_any_append(tmp_path):
    hosts = []
    try:
        with pytest.raises(ValueError, match="exact staged declaration"):
            _setup(tmp_path / "missing.sqlite3", declare_event=False, host_sink=hosts)
    finally:
        for host in hosts:
            await host.aclose()


@pytest.mark.asyncio
async def test_bad_manual_actor_blocks_owner_after_state_handoff(tmp_path):
    owner, _, queue, host, runner, lease, _, events, _, _ = _setup(tmp_path / "actor.sqlite3")
    try:
        with pytest.raises(ValueError, match="authenticated UserActor"):
            owner.changed(_edge())
        assert queue.pending_orders == (AppendOrder(lease.state.cycle_id, 1),)
        assert events.records(EVENT_STREAM) == ()
        with pytest.raises(RuntimeError, match="blocked"):
            owner.changed(_edge(edge_id="edge-2"), user_actor=UserActor("resident", False))
        runner.abort(lease)
    finally:
        await host.aclose()


@pytest.mark.asyncio
@settings(max_examples=3, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.sampled_from(("manual", "unknown", "external_automation")))
async def test_origin_property_event_iff_verified_manual(tmp_path, origin):
    owner, _, _, host, runner, lease, _, events, _, _ = _setup(
        tmp_path / f"origin-{origin}.sqlite3"
    )
    proof = {
        "manual": "approved_physical_control",
        "unknown": "none",
        "external_automation": "automation_execution",
    }[origin]
    try:
        state = owner.changed(_edge(origin, proof))
        assert (len(events.records(EVENT_STREAM)) == 1) == (origin == "manual")
        assert state.fact.value["control_edge_id"] == ("edge-1" if origin == "manual" else None)
        runner.abort(lease)
    finally:
        await host.aclose()
