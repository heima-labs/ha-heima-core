"""Shared candidate builder for recipient and diagnostics tests."""

from custom_components.heima.v3.runtime.change_set_preview import stage_change_set_preview
from custom_components.heima.v3.runtime.change_set_staging import (
    decode_change_set,
    stage_change_set,
)
from custom_components.heima.v3.runtime.registry_candidate import RegistryHASnapshot
from custom_components.heima.v3.runtime.successor_change_set import decode_successor_change_set
from tests.v3.support.successor_builders import stage_decoded_change_set


def recipient_candidate(change_set, active=None, *, person_source=None):
    decoded = (
        decode_change_set(change_set)
        if active is None
        else decode_successor_change_set(change_set, active)
    )
    registry = (
        stage_change_set(decoded, RegistryHASnapshot({}, (), frozenset(), frozenset(), {}))
        if person_source is None
        else stage_decoded_change_set(decoded, with_person=True, person_source=person_source)
    )
    return stage_change_set_preview(
        registry,
        active=active,
        layer5_edits=decoded.layer5_edits,
        layer6_edits=decoded.layer6_edits,
        notify_services=frozenset({"mobile_app_phone"}),
        labels={},
        base_composed_generation_id=None
        if active is None
        else active.producers.manifest.composed_generation_id,
    )
