"""Isolated live probe of Heima's HA State registry adapter."""

import asyncio
import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import callback

from custom_components.heima.v3.adapters.ha.binding_reader import HABindingReader
from custom_components.heima.v3.adapters.ha.calendar_ha_lifecycle import (
    start_ha_calendar_timeline,
)
from custom_components.heima.v3.adapters.ha.calendar_sensor_view import (
    freeze_calendar_sensor_inputs,
)
from custom_components.heima.v3.adapters.ha.sensor_admission import HASensorAdmission
from custom_components.heima.v3.adapters.ha.sensor_reader import HASensorReader
from custom_components.heima.v3.contracts.fact_sources import FactSourceFingerprint
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.contracts.instants import format_instant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.calendar_interpretation import (
    stage_calendar_interpretation,
    stage_keyword_classifier,
)
from custom_components.heima.v3.runtime.calendar_timeline import CalendarTimeline
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.producer_staging import (
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    AttributeReadBinding,
    CalendarWindowReadBinding,
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.state_acceptance import StateAcceptanceCoordinator
from custom_components.heima.v3.runtime.state_producers import (
    FixedStateProducerRegistration,
    prepare_state_producer_generation,
)

_LOGGER = logging.getLogger(__name__)


async def _probe_live_calendar(hass):
    entity_id = "calendar.heima_v3_lab_calendar"
    timeline = CalendarTimeline((entity_id,), ZoneInfo(hass.config.time_zone))
    refreshed = asyncio.Event()
    notifications = []

    def changed(_entity):
        notifications.append(_entity)
        if len(notifications) == 2:
            refreshed.set()

    lifecycle = await start_ha_calendar_timeline(hass, timeline, {entity_id: None}, changed=changed)
    try:
        when = format_instant(datetime.now(UTC))
        view = freeze_calendar_sensor_inputs(timeline, (entity_id,), when)
        interpretation = stage_calendar_interpretation(
            stage_keyword_classifier({"holiday": ["holiday"]}, ["holiday"])
        )
        sensor = SensorDefinition(
            stage_sensor_input(
                StagedSensorRead("lab-calendar", CalendarWindowReadBinding(entity_id)),
                interpretation,
            ),
            Location("casa"),
            "lab.calendar_holiday",
        )
        assessed = HASensorReader(hass.states, calendar_active_now=view.read).assess(sensor, when)
        if not (assessed.available and assessed.value == "holiday"):
            raise RuntimeError("HA live calendar Sensor did not classify active event")
        hass.bus.async_fire(
            "state_changed",
            {"entity_id": entity_id, "old_state": None, "new_state": hass.states.get(entity_id)},
        )
        await asyncio.wait_for(refreshed.wait(), timeout=10)
        if timeline.snapshot(entity_id).status != "ready":
            raise RuntimeError("HA calendar change did not refresh the timeline")
        _LOGGER.warning("HEIMA_V3_LAB_CALENDAR_SENSOR_PASS")
    finally:
        await lifecycle.aclose()


async def async_setup(hass, config):
    hass.states.async_set("sensor.heima_v3_lab_source", "ready", {"value": "ok"})
    reader = HABindingReader(hass.states, lambda _sensor, raw: raw in ("ready", "ok"))
    state = StagedSensorRead("lab-state", StateReadBinding("sensor.heima_v3_lab_source"))
    attribute = StagedSensorRead(
        "lab-attribute", AttributeReadBinding("sensor.heima_v3_lab_source", "value")
    )
    missing = StagedSensorRead("lab-missing", StateReadBinding("sensor.heima_v3_missing"))
    if not (reader.read_sensor(state) and reader.read_sensor(attribute)):
        raise RuntimeError("HA State adapter failed to read real state and attribute")
    if reader.read_sensor(missing):
        raise RuntimeError("HA State adapter treated an absent entity as available")
    hass.states.async_set("sensor.heima_v3_lab_temperature", "20.5", {"unit_of_measurement": "°C"})
    numeric_read = StagedSensorRead(
        "lab-temperature", StateReadBinding("sensor.heima_v3_lab_temperature")
    )
    staged_state = hass.states.get("sensor.heima_v3_lab_temperature")
    registry = build_core_unit_conversion_registry(frozenset({"°C"}), ())
    unit = stage_quantitative_unit_contract(
        source_unit="°C",
        canonical_unit="°C",
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    staged = stage_sensor_input(
        numeric_read,
        NumericInterpretation(),
        unit_contract=unit,
        expected_unit="°C",
        staged_source_unit=staged_state.attributes.get("unit_of_measurement"),
    )
    decoded = []
    numeric_reader = HABindingReader(
        hass.states,
        lambda _sensor, raw: decoded.append(staged.decode(raw)) or decoded[-1].available,
        check_state_source=lambda _sensor, state: staged.check_live_source_unit(
            state.attributes.get("unit_of_measurement")
        ),
    )
    if not numeric_reader.read_sensor(numeric_read) or decoded[-1].value != 20.5:
        raise RuntimeError("HA numeric Sensor did not decode its registered unit")
    hass.states.async_set("sensor.heima_v3_lab_temperature", "68", {"unit_of_measurement": "°F"})
    if numeric_reader.read_sensor(numeric_read) or len(decoded) != 1:
        raise RuntimeError("HA numeric Sensor accepted source-unit drift")
    sensor = SensorDefinition(
        staged,
        Location("casa"),
        "lab.temperature",
        max_source_age=Window(60),
        numeric_bounds=(20, 21),
    )
    hass.states.async_set("sensor.heima_v3_lab_temperature", "20.5", {"unit_of_measurement": "°C"})
    assessed = HASensorReader(hass.states).assess(sensor, format_instant(datetime.now(UTC)))
    if not (assessed.available and assessed.value == 20.5 and assessed.confidence == 1.0):
        raise RuntimeError("HA Sensor assessment rejected a valid current report")
    hass.states.async_set("sensor.heima_v3_lab_temperature", "68", {"unit_of_measurement": "°F"})
    drift = HASensorReader(hass.states).assess(sensor, format_instant(datetime.now(UTC)))
    if drift.available or "source_unit_drift" not in drift.diagnostics:
        raise RuntimeError("HA Sensor assessment accepted a changed unit")
    # This candidate is local to the probe; it is never installed or persisted.
    claim = StaticStateClaim("lab.temperature", Location("casa"), "layer2.registry")
    candidate = compose_fact_producers(
        type_claims=(FactTypeClaim("lab.temperature", "layer2.registry", "state"),),
        state_claims=(claim,),
        room_ids=frozenset(),
        zone_ids=frozenset(),
    )
    hass.states.async_set("sensor.heima_v3_lab_temperature", "20.5", {"unit_of_measurement": "°C"})
    cycle_when = format_instant(datetime.now(UTC))
    manifest = ComposedGenerationManifest(
        "lab-probe-only",
        None,
        tuple(
            LayerGenerationRef(layer, layer + "-lab", layer + "-probe")
            for layer in ("layer2", "layer3", "layer4", "layer5", "layer6")
        ),
        "lab-probe",
        (),
        "system",
        cycle_when,
    )
    prepared = prepare_state_producer_generation(
        manifest,
        candidate,
        (
            FixedStateProducerRegistration(
                claim,
                FactSourceFingerprint(
                    "sensor", "lab-temperature", "temperature", "heima", "lab-sensor", None
                ),
            ),
        ),
    )
    forwarded = []
    coordinator = StateAcceptanceCoordinator(lambda: prepared, lambda _: None)
    cycle = coordinator.begin_cycle(cycle_when, "lab-cycle")
    admitted = HASensorAdmission(
        sensor,
        prepared.bind(claim, lambda: prepared),
        coordinator,
        HASensorReader(hass.states),
        report_diagnostics=lambda _: None,
        forward_state=forwarded.append,
    ).accept(cycle)
    if not (
        admitted is forwarded[0]
        and admitted.fact.value == 20.5
        and admitted.fact.how.available
        and admitted.fact.how.source.source_id == "lab-temperature"
    ):
        raise RuntimeError("HA Sensor did not build one correctly sourced HouseFact")
    coordinator.end_cycle(cycle)
    _LOGGER.warning("HEIMA_V3_LAB_BINDING_READER_PASS real_state_attribute_missing")
    _LOGGER.warning("HEIMA_V3_LAB_NUMERIC_UNIT_GATE_PASS")
    _LOGGER.warning("HEIMA_V3_LAB_SENSOR_ASSESSMENT_PASS")
    _LOGGER.warning("HEIMA_V3_LAB_SENSOR_FACT_PASS")

    @callback
    def on_started(_event):
        hass.async_create_task(_probe_live_calendar(hass))

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, on_started)
    return True
