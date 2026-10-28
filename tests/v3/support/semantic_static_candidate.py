"""Shared builders extracted from runtime/test_semantic_static_candidate.py."""

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.semantic_casa_definition_staging import (
    SemanticInputBinding,
    SemanticResolverDefinition,
)
from custom_components.heima.v3.runtime.semantic_signal_route_staging import (
    RegisteredIndirectRoute,
)
from tests.v3.support.registry_candidate import definitions, sensor, stage

ROOM = Location("room", room_id="living")


CASA = Location("casa")


VERSIONS = {
    "casa_occupancy": 1,
    "presence": 1,
    "occupied_without_residents": 1,
    "room_occupancy": 1,
    "activity": 1,
}


def definition(kind, resolver_id, where, bindings, params=()):
    return SemanticResolverDefinition(resolver_id, kind, where, params, bindings, (), True)


def room():
    return definition(
        "room_occupancy",
        "room",
        ROOM,
        (SemanticInputBinding("physical", "layer2", "occupancy.physical", ROOM),),
    )


def sleep():
    return definition(
        "activity",
        "sleep",
        ROOM,
        (SemanticInputBinding("occupancy", "semantic", "occupancy", ROOM),),
        (("activity_id", "sleeping"),),
    )


def candidate():
    return stage(definitions(sensors=(sensor("occupancy.physical"),)))


def signal():
    return RegisteredIndirectRoute(
        "activity.sleeping.indirect.v1",
        "indirect.semantic_assist.v1",
        "activity",
        (("activity_id", "sleeping"),),
        frozenset(("room",)),
        "active",
        "routine_affinity",
    )
