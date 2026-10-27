"""CA4-161 semantic execution, definition and generation identities."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from custom_components.heima.v3.runtime.semantic_resolver_fingerprints import (
    resolve_semantic_fingerprints,
)

CASA = Location("casa")
ROOM = Location("room", room_id="living")


def definition(resolver_id="presence", *, where=CASA, enabled=True):
    return SemanticResolverDefinition(
        resolver_id,
        "presence",
        where,
        (),
        (SemanticInputBinding("household", "layer2", "presence.household", where),),
        (),
        enabled,
    )


def resolved(*definitions, version=3):
    return resolve_semantic_fingerprints(tuple(definitions), {"presence": version})


def test_id_and_enabled_change_definition_identity_only():
    base = definition()
    current, generation = resolved(base)
    renamed, renamed_generation = resolved(replace(base, resolver_id="other"))
    disabled, disabled_generation = resolved(replace(base, enabled=False))
    assert current[0].execution_fingerprint == renamed[0].execution_fingerprint
    assert current[0].execution_fingerprint == disabled[0].execution_fingerprint
    assert len({generation, renamed_generation, disabled_generation}) == 3
    assert (
        len(
            {
                current[0].definition_fingerprint,
                renamed[0].definition_fingerprint,
                disabled[0].definition_fingerprint,
            }
        )
        == 3
    )


def test_version_scope_and_exact_binding_change_execution_identity():
    base = definition()
    original = resolved(base)[0][0].execution_fingerprint
    assert resolved(base, version=4)[0][0].execution_fingerprint != original
    assert resolved(definition(where=ROOM))[0][0].execution_fingerprint != original
    assert (
        resolved(definition(where=Location("room", room_id="other")))[0][0].execution_fingerprint
        != resolved(definition(where=ROOM))[0][0].execution_fingerprint
    )
    changed_input = replace(
        base,
        input_bindings=(SemanticInputBinding("household", "layer2", "presence.other", CASA),),
    )
    assert resolved(changed_input)[0][0].execution_fingerprint != original
    previous_input = replace(
        base,
        input_bindings=(replace(base.input_bindings[0], previous_cycle=True),),
    )
    assert resolved(previous_input)[0][0].execution_fingerprint != original


def test_casa_identity_has_no_room_inventory_dependency():
    base = definition()
    first, generation = resolved(base)
    # No room inventory enters the casa payload; restaging the same definition is stable.
    second, repeated_generation = resolved(base)
    assert first == second
    assert generation == repeated_generation
    assert first[0].zone_members is None


def test_versioned_signal_binding_changes_execution_identity():
    base = definition()
    first = resolve_semantic_fingerprints((base,), {"presence": 3}, {"presence": ("sig", 1)})
    changed = resolve_semantic_fingerprints((base,), {"presence": 3}, {"presence": ("sig", 2)})
    assert first[0][0].execution_fingerprint != changed[0][0].execution_fingerprint
    assert first[1] != changed[1]


def test_empty_duplicate_and_invalid_core_version_boundaries():
    assert resolved()[1] == resolve_semantic_fingerprints((), {})[1]
    with pytest.raises(ValueError, match="Duplicate"):
        resolved(definition(), definition())
    for version in (None, 0, True, "3"):
        with pytest.raises(ValueError, match="implementation version"):
            resolved(definition(), version=version)
    with pytest.raises(ValueError, match="zone members"):
        resolved(definition(where=Location("zone", zone_id="ground")))


@settings(max_examples=12, deadline=None)
@given(st.permutations(("a", "b", "c")))
def test_property_generation_is_order_independent(ids):
    members = tuple(definition(identifier) for identifier in ids)
    resolved_members, generation = resolved(*members)
    assert tuple(item.definition.resolver_id for item in resolved_members) == ("a", "b", "c")
    assert generation == resolved(*(definition(identifier) for identifier in ("a", "b", "c")))[1]
