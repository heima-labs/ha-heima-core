"""CA4-156 numeric Formula contracts resolve in candidate DAG order."""

import json
from dataclasses import replace
from hashlib import sha256

import pytest
from hypothesis import given
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.declared_context_staging import GuestStayDefaults
from custom_components.heima.v3.runtime.formula_registry import CoreFormulaRegistry
from custom_components.heima.v3.runtime.fusion_staging import (
    FactRef,
    FormulaStrategy,
    FusionRule,
)
from custom_components.heima.v3.runtime.layer2_record import (
    read_layer2_record,
)
from custom_components.heima.v3.runtime.numeric_formula_binding import (
    register_core_numeric_formulas,
)
from custom_components.heima.v3.runtime.numeric_interpretation import (
    NumericInterpretation,
    build_core_unit_conversion_registry,
    stage_quantitative_unit_contract,
)
from custom_components.heima.v3.runtime.read_binding_inventory import (
    StagedSensorRead,
    StateReadBinding,
)
from custom_components.heima.v3.runtime.registry_candidate import (
    RegistryDefinitions,
    RegistryHASnapshot,
)
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.sensor_input_staging import stage_sensor_input
from custom_components.heima.v3.runtime.sensor_staging import SensorDefinition
from custom_components.heima.v3.runtime.staging_error import StagingFailure
from custom_components.heima.v3.storage.read_composed_generation import StoredLayerDefinition
from custom_components.heima.v3.storage.restage_supported_layer2_archive import (
    restage_supported_layer2_archive,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    stage_layer2_registry_record,
)
from tests.v3.support.room_builders import stage_test_registry_candidate

ROOM = Location("room", room_id="living")
HOUSE = Location("casa")


def _sensor(sensor_id, fact_type, where, unit, registry):
    contract = stage_quantitative_unit_contract(
        source_unit=unit,
        canonical_unit=unit,
        source_unit_authority="ha_state_metadata",
        conversion_ref=None,
        registry=registry,
    )
    return SensorDefinition(
        stage_sensor_input(
            StagedSensorRead(sensor_id, StateReadBinding(f"sensor.{sensor_id}")),
            NumericInterpretation(),
            unit_contract=contract,
            expected_unit=unit,
            staged_source_unit=unit,
        ),
        where,
        fact_type,
    )


def _candidate(outdoor_unit="°C", source_unit="°C", missing_self=False):
    units = build_core_unit_conversion_registry(frozenset({"°C", "%", "W/m²"}), ())
    sensors = (
        _sensor("indoor", "lab.indoor", ROOM, source_unit, units),
        _sensor("outdoor", "lab.outdoor", HOUSE, outdoor_unit, units),
    )
    difference = FusionRule(
        "delta",
        (FactRef("lab.indoor", ROOM), FactRef("lab.outdoor", HOUSE)),
        FormulaStrategy("numeric.difference.v1", {"source_unit": source_unit}),
        "lab.delta",
        ROOM,
    )
    hysteresis = FusionRule(
        "hot",
        (FactRef("lab.delta", ROOM),)
        if missing_self
        else (FactRef("lab.delta", ROOM), FactRef("lab.hot", ROOM, True)),
        FormulaStrategy(
            "numeric.hysteresis_condition.v1",
            {
                "source_unit": source_unit,
                "direction": "above",
                "entry_threshold": 4,
                "exit_threshold": 2,
            },
        ),
        "lab.hot",
        ROOM,
    )
    formulas = CoreFormulaRegistry()
    register_core_numeric_formulas(formulas)
    formulas.freeze()
    return stage_test_registry_candidate(
        "numeric-g1",
        RegistryDefinitions(
            (Room("living", "living", "Living", 0),),
            (),
            (),
            (),
            (),
            sensors,
            (hysteresis, difference),
            (),
            (),
            GuestStayDefaults(("living",)),
        ),
        RegistryHASnapshot(
            {},
            (),
            frozenset(),
            frozenset(),
            {},
            {"sensor.indoor": source_unit, "sensor.outdoor": outdoor_unit},
        ),
        core_channel_bindings=(),
        formulas=formulas,
    )


def test_numeric_difference_then_self_memory_hysteresis_resolve_in_dag_order():
    candidate = _candidate()
    assert candidate.fusions.evaluation_order == ("delta", "hot")
    assert candidate.fusions.value_contracts[("lab.delta", ROOM)] == FactValueContract(
        "numeric", canonical_unit="°C"
    )
    assert candidate.fusions.value_contracts[("lab.hot", ROOM)] == FactValueContract("boolean")
    assert candidate.fusions.formula_plans["hot"].binding.permitted_previous_positions == frozenset(
        {1}
    )


def test_numeric_difference_rejects_staged_input_unit_mismatch():
    with pytest.raises(StagingFailure) as caught:
        _candidate(outdoor_unit="%")
    failure = caught.value
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == ("invalid_value", "/inputs/1/fact_type", {}, "layer2", "fusion_rule", "delta")


def test_hysteresis_requires_previous_cycle_self_input():
    with pytest.raises(StagingFailure) as caught:
        _candidate(missing_self=True)
    failure = caught.value
    assert (
        failure.code,
        failure.field_path,
        failure.params,
        failure.owner_layer,
        failure.object_kind,
        failure.object_id,
    ) == ("required", "/inputs", {}, "layer2", "fusion_rule", "hot")


@given(st.sampled_from(("°C", "%", "W/m²")))
def test_property_numeric_formula_contract_follows_source_unit(unit):
    candidate = _candidate(outdoor_unit=unit, source_unit=unit)
    assert candidate.fusions.value_contracts[("lab.delta", ROOM)] == FactValueContract(
        "numeric", canonical_unit=unit
    )
    assert candidate.fusions.value_contracts[("lab.hot", ROOM)] == FactValueContract("boolean")


def test_numeric_formula_archive_restages_same_dag_and_contracts():
    original = _candidate()
    record = stage_layer2_registry_record(original)
    archive = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    formulas = CoreFormulaRegistry()
    register_core_numeric_formulas(formulas)
    formulas.freeze()
    resumed = restage_supported_layer2_archive(
        archive,
        RegistryHASnapshot(
            {},
            (),
            frozenset(),
            frozenset(),
            {},
            {"sensor.indoor": "°C", "sensor.outdoor": "°C"},
        ),
        core_channel_bindings=(),
        unit_registry=build_core_unit_conversion_registry(frozenset({"°C", "%"}), ()),
        formulas=formulas,
    )
    assert resumed.definition_fingerprint == original.definition_fingerprint
    assert resumed.fusions.evaluation_order == ("delta", "hot")
    assert resumed.fusions.value_contracts == original.fusions.value_contracts
    assert resumed.fusions.semantic_fingerprints == original.fusions.semantic_fingerprints


def test_numeric_formula_archive_requires_registered_formula_and_valid_configuration():
    record = stage_layer2_registry_record(_candidate())
    archive = read_layer2_record(StoredLayerDefinition(record.ref, record.definition_bytes))
    snapshot = RegistryHASnapshot(
        {},
        (),
        frozenset(),
        frozenset(),
        {},
        {"sensor.indoor": "°C", "sensor.outdoor": "°C"},
    )
    units = build_core_unit_conversion_registry(frozenset({"°C", "%"}), ())
    with pytest.raises(ValueError, match="registered core formula"):
        restage_supported_layer2_archive(
            archive,
            snapshot,
            core_channel_bindings=(),
            unit_registry=units,
        )

    raw = json.loads(archive.definition_bytes)
    formula = next(item for item in raw["objects"] if item["object_id"] == "delta")
    formula["definition"]["strategy"]["configuration"] = {"source_unit": []}
    encoded = canonical_json_bytes(raw)
    altered = read_layer2_record(
        StoredLayerDefinition(
            replace(archive.ref, definition_fingerprint=sha256(encoded).hexdigest()), encoded
        )
    )
    formulas = CoreFormulaRegistry()
    register_core_numeric_formulas(formulas)
    formulas.freeze()
    with pytest.raises(ValueError, match="source_unit|configuration"):
        restage_supported_layer2_archive(
            altered,
            snapshot,
            core_channel_bindings=(),
            unit_registry=units,
            formulas=formulas,
        )
