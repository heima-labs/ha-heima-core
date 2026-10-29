"""Shared Actuator observation-cycle builder."""

import sqlite3
from functools import partial

from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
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
from custom_components.heima.v3.runtime.actuator_observation_cycle_owner import (
    ActuatorObservationCycleOwner,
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
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
)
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
from custom_components.heima.v3.storage.sqlite_cycle_batch import (
    prepare_cycle_batch_schema,
)
from custom_components.heima.v3.storage.sqlite_transactions import (
    SQLiteTransactionWriter,
)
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


def setup(path, *, declare_event=True, host_sink=None, extra_unbound=False):
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
    rooms = stage_rooms((Room("living", None, "Living", 0),), ha_area_names={})
    zones = stage_zones((), (), rooms=rooms)
    actuators = stage_actuators(
        (
            *(
                (ActuatorDefinition("a_unbound", "light.unbound", ROOM),)
                if extra_unbound
                else ()
            ),
            ActuatorDefinition(
                "lamp",
                "light.lamp",
                ROOM,
                channels=(
                    ActuatorChannel(
                        "on_off", "binary", "binary_state_v1", "ha_binary_v1"
                    ),
                ),
            ),
        ),
        rooms=rooms,
        zones=zones,
        topology=stage_topology((), rooms=rooms),
        ha_entity_names={"light.lamp": "Lamp", "light.unbound": "Unbound"},
        core_bindings=(
            CoreChannelBinding(
                "binary", "binary_state_v1", "ha_binary_v1", frozenset({"light"}), True
            ),
        ),
    )
    (claim,) = actuator_channel_state_claims(actuators)
    composition = compose_fact_producers(
        type_claims=(
            FactTypeClaim(
                "actuator.channel_state.*", "layer0.channel_observation", "state"
            ),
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
    source = FactSourceFingerprint(
        "system", "lamp", "channel_observation", "heima", None, None
    )
    generation = prepare_state_producer_generation(
        manifest, composition, (FixedStateProducerRegistration(claim, source),)
    )

    def reader():
        return generation

    coordinator = StateAcceptanceCoordinator(
        reader, lambda _: None, last_cycle_when=FLOOR
    )
    runner = Layer01CycleRunner(
        TimingClock(
            CycleClock(FLOOR),
            _Source(),
            AtJobScheduler(_Timer()),
            lambda _: None,
            lambda _: None,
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
    state_buffer = StateTransitionBuffer(
        {state_identity_key(claim.fact_type, ROOM): Window(900)}
    )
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
    return (
        owner,
        batch,
        queue,
        host,
        runner,
        lease,
        state_buffer,
        event_buffer,
        claim,
        diagnostics,
    )
