"""Semantic staging reads exact candidate Layer-2 value contracts."""

from types import MappingProxyType

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_value_contract import FactValueContract
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_layer2_contract_inventory import (
    semantic_layer2_contract_inventory,
)
from tests.v3.support.registry_candidate import definitions as _definitions
from tests.v3.support.registry_candidate import sensor as _sensor
from tests.v3.support.registry_candidate import stage as _stage


def test_empty_candidate_freezes_exact_core_layer2_contracts():
    inventory = semantic_layer2_contract_inventory(_stage())
    casa = Location("casa")
    assert inventory == {
        ("presence.household", casa): FactValueContract("boolean"),
        ("occupancy.physical", casa): FactValueContract("boolean"),
        ("household.guest_stay", casa): _stage().fusions.value_contracts[
            ("household.guest_stay", casa)
        ],
        ("household.planned_absence", casa): _stage().fusions.value_contracts[
            ("household.planned_absence", casa)
        ],
    }
    with pytest.raises(TypeError):
        inventory[("other", casa)] = FactValueContract("boolean")


def test_sensor_candidate_adds_exact_room_contract():
    candidate = _stage(_definitions(sensors=(_sensor(),)))
    inventory = semantic_layer2_contract_inventory(candidate)
    assert inventory[("lab.status", Location("room", room_id="living"))] == FactValueContract(
        "boolean"
    )
    assert set(inventory) == {
        (claim.fact_type, claim.where) for claim in candidate.fusions.producers.state_claims
    }


def test_claim_contract_mismatch_and_non_contract_reject():
    candidate = _stage()
    object.__setattr__(candidate.fusions, "value_contracts", MappingProxyType({}))
    with pytest.raises(ValueError, match="inventories differ"):
        semantic_layer2_contract_inventory(candidate)
    candidate = _stage()
    bad = dict(candidate.fusions.value_contracts)
    bad[("presence.household", Location("casa"))] = "boolean"
    object.__setattr__(candidate.fusions, "value_contracts", MappingProxyType(bad))
    with pytest.raises(TypeError, match="non-contract"):
        semantic_layer2_contract_inventory(candidate)


@settings(max_examples=12)
@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=8))
def test_property_one_staged_sensor_has_one_exact_contract(name):
    fact_type = f"lab.{name}"
    candidate = _stage(_definitions(sensors=(_sensor(fact_type),)))
    inventory = semantic_layer2_contract_inventory(candidate)
    assert inventory[(fact_type, Location("room", room_id="living"))] == FactValueContract(
        "boolean"
    )
    assert len(inventory) == 5
