"""Run staged Sensor and Actuator reads in one HA cycle and durable batch."""

import asyncio
import logging
from collections.abc import Callable
from hashlib import sha256
from importlib import import_module
from typing import Any
from uuid import uuid4

from ...contracts.canonical_json import canonical_json_bytes
from ...contracts.fact_state import state_identity_key
from ...contracts.timing import Window
from ...runtime.active_intake import collect_active_intake
from ...runtime.actuator_channel_state_claims import actuator_channel_state_claims
from ...runtime.actuator_observation_cycle_ingress import (
    ActuatorObservationCycleIngress,
)
from ...runtime.actuator_observation_cycle_owner import ActuatorObservationCycleOwner
from ...runtime.actuator_observation_edge import ActuatorObservationEdgeNormalizer
from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.cycle_runner import Layer01CycleRunner
from ...runtime.event_buffer import EventOccurrenceBuffer
from ...runtime.event_claim_admission import (
    EventClaimAdmission,
    ProducerDiagnosticLedger,
)
from ...runtime.fact_retry_queue import FactRetryQueue
from ...runtime.history_view_requirement_staging import EventBufferStream
from ...runtime.in_process_continuity import InProcessContinuity
from ...runtime.previous_cycle import PreviousCycleOwner
from ...runtime.producer_staging import StaticStateClaim
from ...runtime.queue_loss import LossStreamBinding
from ...runtime.read_binding_inventory import StagedReadBindingInventory
from ...runtime.state_acceptance import StateAcceptanceCoordinator
from ...runtime.state_buffer import StateTransitionBuffer
from ...runtime.timing import AtJobScheduler
from ...runtime.timing_clock import TimingClock
from ...storage.accounting_inventory import AccountingInventory
from ...storage.loss_free_cycle_owner import LossFreeCycleOwner
from .actuator_reader import (
    CoreObservedFacet,
    HAActuatorChannelReader,
    extract_binary_light_state,
)
from .clock_source import SystemClockSource
from .monotonic_timer import AsyncioMonotonicTimer
from .sensor_admission import HASensorAdmission
from .sensor_reader import HASensorReader
from .startup import HAStartupRuntime

_LOGGER = logging.getLogger(__name__)


class HAActiveCycle:
    """One active generation's serialized, fail-closed HA cycle owner.

    The startup interruption remains open until the complete continuity owner
    introduced by I2d can acknowledge it. A failed batch blocks later cycles,
    preserving its queued facts and preventing a false loss-free claim.
    """

    def __init__(
        self, hass: Any, runtime: HAStartupRuntime, preview: ChangeSetPreview
    ) -> None:
        self._hass = hass
        self._runtime = runtime
        self._preview = preview
        sensors = preview.registry.sensors.sensors
        actuators = preview.registry.actuators.actuators
        channel_claims = actuator_channel_state_claims(preview.registry.actuators)
        manual_streams = tuple(
            sorted(
                {
                    EventBufferStream("actuator.manual_control", actuator.where)
                    for actuator in actuators
                    if actuator.channels
                },
                key=repr,
            )
        )
        self._inventory = StagedReadBindingInventory(
            preview.producers.manifest.composed_generation_id,
            tuple(sensor.sensor_input.read for sensor in sensors),
        )
        self._queue = FactRetryQueue(
            (
                *(
                    LossStreamBinding(
                        "sensor."
                        + sha256(canonical_json_bytes(sensor.sensor_id)).hexdigest(),
                        "state",
                        sensor.fact_type,
                        sensor.where,
                    )
                    for sensor in sensors
                ),
                *(
                    LossStreamBinding(
                        "channel."
                        + claim.fact_type.removeprefix("actuator.channel_state."),
                        "state",
                        claim.fact_type,
                        claim.where,
                    )
                    for claim in channel_claims
                ),
                *(
                    LossStreamBinding(
                        "manual."
                        + sha256(canonical_json_bytes(stream.where.key)).hexdigest(),
                        "event",
                        stream.fact_type,
                        stream.where,
                    )
                    for stream in manual_streams
                ),
            ),
            capacity_bytes=32 * 1024 * 1024,
        )
        self._buffer = StateTransitionBuffer(
            {
                state_identity_key(sensor.fact_type, sensor.where): Window(900)
                for sensor in sensors
            }
            | {
                state_identity_key(claim.fact_type, claim.where): Window(900)
                for claim in channel_claims
            }
        )
        self._event_buffer = EventOccurrenceBuffer(
            {stream: Window(900) for stream in manual_streams}
        )
        self._continuity = InProcessContinuity(
            manual_streams,
            generation_id=preview.producers.manifest.composed_generation_id,
        )
        self._event_diagnostics = ProducerDiagnosticLedger()
        self._event_claims = EventClaimAdmission(
            preview.producers.composition, self._event_diagnostics
        )
        self._normalizer = ActuatorObservationEdgeNormalizer()
        self._accounting = AccountingInventory()
        self._run_id = uuid4().hex
        self._clock_bad = False
        self._clock = TimingClock(
            runtime.cycle_clock,
            SystemClockSource(),
            AtJobScheduler(AsyncioMonotonicTimer(hass.loop)),
            self._observe_clock,
            lambda fault: _LOGGER.error("Heima V3 clock rearm failed: %s", fault),
        )
        self._coordinator = StateAcceptanceCoordinator(
            self._read_active,
            lambda errors: _LOGGER.warning(
                "Heima V3 state admission diagnostics: %s", errors
            ),
            last_cycle_when=runtime.durable_clock_floor,
        )
        self._runner = Layer01CycleRunner(
            self._clock,
            self._coordinator,
            PreviousCycleOwner(()),
            self._finish_clock,
        )
        self._reader = HASensorReader(hass.states)
        self._pending = False
        self._task: asyncio.Task[None] | None = None
        self._unsubscribe: Callable[[], None] | None = None
        self._blocked = False
        self._closed = False

    def _read_active(self):
        active = self._runtime.active_composition
        return active.producers if active is self._preview else None

    def _current_inventory(self) -> StagedReadBindingInventory:
        if self._runtime.active_composition is not self._preview:
            raise RuntimeError("Active Sensor inventory changed during intake")
        return self._inventory

    def _observe_clock(self, comparison) -> None:
        if comparison.gap is not None:
            self._clock_bad = True

    def _finish_clock(self, _tick) -> None:
        if self._clock_bad:
            raise RuntimeError("Clock gap requires durable continuity integration")

    def start(self) -> None:
        """Subscribe only to the staged HA entities, then read the initial state."""
        event = import_module("homeassistant.helpers.event")
        ha_core = import_module("homeassistant.core")
        entity_ids = tuple(
            sorted(
                {sensor.binding.entity_id for sensor in self._inventory.sensors}
                | {
                    actuator.entity_id
                    for actuator in self._preview.registry.actuators.actuators
                }
            )
        )

        @ha_core.callback
        def on_state_changed(_event: Any) -> None:
            self.request_cycle()

        self._unsubscribe = event.async_track_state_change_event(
            self._hass, entity_ids, on_state_changed
        )
        self.request_cycle()

    def request_cycle(self) -> None:
        if self._closed or self._blocked:
            return
        self._pending = True
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain())

    async def _drain(self) -> None:
        while self._pending and not self._closed:
            self._pending = False
            try:
                await self.run_once()
            except Exception:
                self._blocked = True
                _LOGGER.exception("Heima V3 active HA cycle blocked")

    async def run_once(self) -> None:
        """Admit staged Actuator and Sensor observations before the input barrier."""
        if self._closed or self._blocked:
            raise RuntimeError("Active Sensor cycle is closed or blocked")
        lease = self._runner.begin("ha-cycle-" + uuid4().hex)
        batch = LossFreeCycleOwner(
            self._queue,
            self._accounting,
            self._runtime.writer_host,
            run_id=self._run_id,
            cycle_id=lease.state.cycle_id,
        )

        def forward(transition) -> None:
            self._buffer.append(transition)
            batch.admit_state(transition)

        admissions = {
            sensor.sensor_id: HASensorAdmission(
                sensor,
                self._preview.producers.bind(
                    StaticStateClaim(sensor.fact_type, sensor.where, "layer2.registry"),
                    self._read_active,
                ),
                self._coordinator,
                self._reader,
                report_diagnostics=lambda items: _LOGGER.warning(
                    "Heima V3 Sensor diagnostics: %s", items
                ),
                forward_state=forward,
            )
            for sensor in self._preview.registry.sensors.sensors
        }
        try:
            if any(
                actuator.channels
                for actuator in self._preview.registry.actuators.actuators
            ):
                actuator_owner = ActuatorObservationCycleOwner(
                    actuators=self._preview.registry.actuators,
                    generation=self._preview.producers,
                    read_active=self._read_active,
                    coordinator=self._coordinator,
                    lease=lease,
                    batch=batch,
                    state_buffer=self._buffer,
                    event_claims=self._event_claims,
                    event_buffer=self._event_buffer,
                    continuity=self._continuity,
                )
                ingress = ActuatorObservationCycleIngress(
                    self._normalizer, actuator_owner, self._coordinator, lease
                )
                for actuator in self._preview.registry.actuators.actuators:
                    for channel in actuator.channels:
                        HAActuatorChannelReader(
                            self._preview.registry.actuators,
                            actuator.actuator_id,
                            channel.controlled_channel,
                            contract_id=channel.observable_state_contract_id,
                            adapter_id=channel.actuation_adapter_id,
                            facets=(CoreObservedFacet("power", 5),),
                            extract=extract_binary_light_state,
                            states=self._hass.states,
                            ingress=ingress,
                        ).read(lease.tick.when)
            collect_active_intake(
                cycle_id=lease.state.cycle_id,
                capture_barrier=lambda: self._runner.capture_after_intake(lease),
                current_inventory=self._current_inventory,
                read_sensor=lambda staged: (
                    admissions[staged.sensor_id].accept_reading(lease.state).available
                ),
                source_health=lambda: self._hass.is_running,
            )
            completed = self._runner.complete(
                lease, self._runner.final_state_facts(lease)
            )
        except Exception:
            self._runner.abort(lease)
            self._blocked = True
            raise
        try:
            batch.seal(
                completed, completed_at=self._clock.read_execution().cycle_instant
            )
            attempt = batch.dispatch()
            try:
                completion = await self._runtime.writer_host.wait(attempt)
            except BaseException:
                completion = await self._runtime.writer_host.wait(attempt)
                batch.settle(attempt, completion)
                raise
            batch.settle(attempt, completion)
            if completion.error is not None:
                raise RuntimeError(
                    "Active Sensor batch was not committed"
                ) from completion.error
        except BaseException:
            self._blocked = True
            raise

    async def aclose(self) -> None:
        self._closed = True
        unsubscribe = self._unsubscribe
        if unsubscribe is not None:
            unsubscribe()
            self._unsubscribe = None
        task = self._task
        if task is not None:
            await task
