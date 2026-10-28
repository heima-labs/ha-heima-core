"""Solar Formula composition reserves the core Sun pair and observer identity."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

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
from custom_components.heima.v3.storage.layer2_definition_archive import (
    read_layer2_definition_archive,
)
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)


def _definitions(*, solar=True):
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
    return RegistryDefinitions(
        rooms=(Room("living", None, "Living", 0),),
        zones=(),
        zone_roles=(),
        openings=(Opening("window", "living", "window", "south"),),
        persons=(),
        sensors=(),
        fusions=(rule,) if solar else (),
        actuators=(),
        declared_context_sources=(),
        guest_stay_defaults=GuestStayDefaults(("living",)),
    )


def _snapshot(fingerprint="a" * 64):
    return RegistryHASnapshot(
        {},
        (),
        frozenset(),
        frozenset(),
        {},
        solar_observer_location_fingerprint=fingerprint,
    )


def _units(*, conversion=True):
    return build_core_unit_conversion_registry(
        frozenset({"deg", "rad"}), (solar_angle_conversion(),) if conversion else ()
    )


def _stage(definitions=None, snapshot=None, units=None):
    return stage_registry_candidate(
        "g1",
        definitions or _definitions(),
        snapshot or _snapshot(),
        core_channel_bindings=(),
        formulas=build_core_formula_registry(),
        core_unit_registry=units or _units(),
    )


def test_solar_candidate_installs_exact_pair_and_claims():
    candidate = _stage()
    assert tuple(candidate.sensors.by_id) == ("solar_elevation", "solar_azimuth")
    claims = {(claim.fact_type, claim.where) for claim in candidate.sensors.producers.state_claims}
    assert claims == {
        ("external.solar_elevation", Location("casa")),
        ("external.solar_azimuth", Location("casa")),
    }
    assert candidate.fusions.rules[0].fusion_id == "solar"


def test_observer_location_changes_only_sun_execution_fingerprints():
    first = _stage()
    second = _stage(snapshot=_snapshot("b" * 64))
    assert set(first.sensors.semantic_fingerprints) == {"solar_elevation", "solar_azimuth"}
    assert all(
        first.sensors.semantic_fingerprints[sensor_id]
        != second.sensors.semantic_fingerprints[sensor_id]
        for sensor_id in first.sensors.semantic_fingerprints
    )
    assert first.definition_fingerprint != second.definition_fingerprint
    assert first.fusions.semantic_fingerprints == second.fusions.semantic_fingerprints


@settings(max_examples=12, derandomize=True)
@given(st.text(alphabet="0123456789abcdef", min_size=64, max_size=64))
def test_property_solar_observer_identity_is_deterministic(fingerprint):
    first = _stage(snapshot=_snapshot(fingerprint))
    second = _stage(snapshot=_snapshot(fingerprint))
    assert first.definition_bytes == second.definition_bytes
    assert first.sensors.semantic_fingerprints == second.sensors.semantic_fingerprints


@pytest.mark.parametrize("fingerprint", [None, "", "a" * 63, "G" * 64])
def test_solar_candidate_needs_valid_observer_location_identity(fingerprint):
    with pytest.raises(ValueError, match="observer-location"):
        _stage(snapshot=_snapshot(fingerprint))


def test_solar_candidate_rejects_missing_conversion_or_registry():
    with pytest.raises(ValueError):
        _stage(units=_units(conversion=False))
    with pytest.raises(ValueError, match="core unit registry"):
        stage_registry_candidate(
            "g1",
            _definitions(),
            _snapshot(),
            core_channel_bindings=(),
            formulas=build_core_formula_registry(),
        )


def test_no_solar_rule_does_not_install_pair_or_depend_on_observer_location():
    definitions = _definitions(solar=False)
    first = _stage(definitions=definitions)
    second = _stage(definitions=definitions, snapshot=_snapshot("b" * 64))
    assert first.sensors.sensors == ()
    assert first.definition_fingerprint == second.definition_fingerprint


def test_declared_sensor_cannot_take_reserved_sun_identity():
    generated = _stage().sensors.by_id["solar_elevation"]
    definitions = replace(_definitions(), sensors=(generated,))
    with pytest.raises(ValueError):
        _stage(definitions=definitions)


def test_solar_archive_restages_exact_execution_and_rejects_changed_observer():
    original = _stage()
    record = stage_layer2_registry_record(original)
    archive = read_layer2_definition_archive(
        StoredLayerDefinition(record.ref, record.definition_bytes)
    )
    restored = restage_supported_layer2_archive(
        archive,
        _snapshot(),
        core_channel_bindings=(),
        unit_registry=_units(),
        formulas=build_core_formula_registry(),
    )
    assert restored.definition_bytes == original.definition_bytes
    with pytest.raises(ValueError, match="differs from stored archive"):
        restage_supported_layer2_archive(
            archive,
            _snapshot("b" * 64),
            core_channel_bindings=(),
            unit_registry=_units(),
            formulas=build_core_formula_registry(),
        )
