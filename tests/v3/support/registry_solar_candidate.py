"""Shared builders extracted from runtime/test_registry_solar_candidate.py."""

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.core_formula_bootstrap import build_core_formula_registry
from custom_components.heima.v3.runtime.core_solar_sensors import solar_angle_conversion
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.fusion_staging import FactRef, FormulaStrategy, FusionRule
from custom_components.heima.v3.runtime.numeric_interpretation import (
    build_core_unit_conversion_registry,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
    stage_registry_candidate,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.topology_staging import Opening


def build_definitions(*, solar=True):
    rule = FusionRule(
        "solar",
        (
            FactRef("external.solar_elevation", Location("casa")),
            FactRef("external.solar_azimuth", Location("casa")),
        ),
        FormulaStrategy(
            "environment.solar_incidence.v1",
            {"opening_id": "window", "solar_binding_id": "shade", "mode": "geometry_proxy"},
        ),
        "environment.solar_incidence_proxy.shade",
        Location("room", room_id="living"),
    )
    rooms = (Room("living", "living", "Living", 0),)
    from tests.v3.support.room_builders import room_inputs

    inventory, answers = room_inputs(rooms)
    return RegistryDefinitions(
        rooms=rooms,
        zones=(),
        zone_roles=(),
        openings=(Opening("window", "living", "window", "south"),),
        persons=(),
        sensors=(),
        fusions=(rule,) if solar else (),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
        inventory_snapshot=inventory,
        derivation_answers=answers,
    )


def build_snapshot(fingerprint="a" * 64):
    return RegistryHASnapshot(
        {},
        (),
        frozenset(),
        frozenset(),
        {},
        solar_observer_location_fingerprint=fingerprint,
    )


def build_units(*, conversion=True):
    return build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),) if conversion else ()
    )


definitions = build_definitions
snapshot = build_snapshot
units = build_units


def stage(definitions=None, snapshot=None, units=None):
    return stage_registry_candidate(
        "g1",
        definitions or build_definitions(),
        snapshot or build_snapshot(),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_unit_registry=units or build_units(),
    )
