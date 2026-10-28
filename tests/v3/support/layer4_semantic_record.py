"""Shared builders extracted from storage/test_layer4_semantic_record.py."""

from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from tests.v3.support.semantic_static_candidate import VERSIONS, candidate


def stage(definitions, *, version=1):
    return stage_semantic_static_candidate(
        candidate(),
        definitions,
        core_versions={**VERSIONS, "room_occupancy": version},
        indirect_contracts=(),
    )
