"""Shared builders extracted from runtime/test_registry_candidate.py."""

from dataclasses import replace

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_formula_bootstrap import (
    build_core_formula_registry,
)
from custom_components.heima.v3.runtime.declared_context_staging import (
    GuestStayDefaults,
)
from custom_components.heima.v3.runtime.mapping_interpretation import (
    stage_mapping_interpretation,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from tests.v3.support.room_builders import room_inputs


def build_definitions(**changes):
    baseline = RegistryDefinitions(
        rooms=(Room("living", "living", "Living", 0),),
        zones=(),
        zone_roles=(),
        openings=(),
        persons=(),
        sensors=(),
        fusions=(),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )
    requested = replace(baseline, **changes)
    snapshot, answers = room_inputs(requested.rooms)
    return replace(
        requested,
        inventory_snapshot=changes.get("inventory_snapshot", snapshot),
        derivation_answers=changes.get("derivation_answers", answers),
    )


def build_snapshot(**changes):
    baseline = RegistryHASnapshot({}, (), frozenset(), frozenset(), {})
    return replace(baseline, **changes)


definitions = build_definitions
snapshot = build_snapshot


def stage(definitions=None, snapshot=None, bindings=(), formulas=None):
    return stage_registry_candidate(
        "g1",
        build_definitions() if definitions is None else definitions,
        build_snapshot() if snapshot is None else snapshot,
        core_channel_bindings=bindings,
        formulas=build_core_formula_registry() if formulas is None else formulas,
    )


def sensor(fact_type="lab.status", *, observation="none"):
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead("status", StateReadBinding("binary_sensor.status")),
            stage_mapping_interpretation({"on": True}, default=False),
        ),
        Location("room", room_id="living"),
        fact_type,
        recovery_observation=observation,
    )
