"""Exact Layer-4 upstream impact through the validated semantic DAG."""

from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.semantic_static_candidate import (
    stage_semantic_static_candidate,
)
from custom_components.heima.v3.runtime.semantic_upstream_consumer_impact import (
    compare_semantic_upstream_input_impacts,
)
from tests.v3.runtime.test_semantic_static_candidate import (
    VERSIONS,
    candidate,
    room,
    signal,
    sleep,
)


def _stage(definitions, *, room_version=1, signal_version=1):
    versions = {**VERSIONS, "room_occupancy": room_version}
    return stage_semantic_static_candidate(
        candidate(),
        definitions,
        core_versions=versions,
        indirect_contracts=(replace(signal(), contract_version=signal_version),),
    )


def test_upstream_version_change_impacts_bound_activity_without_nested_fingerprint():
    active = _stage((room(), sleep()))
    changed = _stage((room(), sleep()), room_version=2)
    assert next(
        item.execution_fingerprint
        for item in active.resolved_definitions
        if item.definition.resolver_id == "sleep"
    ) == next(
        item.execution_fingerprint
        for item in changed.resolved_definitions
        if item.definition.resolver_id == "sleep"
    )
    assert [
        (entry.consumer_id, entry.classification)
        for entry in compare_semantic_upstream_input_impacts(active, changed)
    ] == [("sleep", "semantic_only")]


def test_removed_upstream_breaks_active_consumer_even_if_candidate_drops_it():
    active = _stage((room(), sleep()))
    changed = _stage(())
    assert [
        (entry.consumer_id, entry.classification)
        for entry in compare_semantic_upstream_input_impacts(active, changed)
    ] == [("sleep", "breaking")]


def test_directly_edited_consumer_is_omitted_but_source_change_is_still_seen():
    active = _stage((room(), sleep()))
    changed = _stage((room(), sleep()), room_version=2)
    assert (
        compare_semantic_upstream_input_impacts(
            active, changed, directly_edited_ids=frozenset(("sleep",))
        )
        == ()
    )


def test_unrelated_signal_change_and_identical_generation_have_no_upstream_impact():
    active = _stage((room(), sleep()))
    assert compare_semantic_upstream_input_impacts(active, active) == ()
    changed = _stage((room(), sleep()), signal_version=2)
    assert compare_semantic_upstream_input_impacts(active, changed) == ()


@pytest.mark.parametrize(
    "active,candidate,edited",
    [
        (None, None, frozenset()),
        (_stage((room(), sleep())), None, frozenset()),
        (_stage((room(), sleep())), _stage((room(), sleep())), {"sleep"}),
        (_stage((room(), sleep())), _stage((room(), sleep())), frozenset((1,))),
    ],
)
def test_unstaged_inputs_reject(active, candidate, edited):
    with pytest.raises(TypeError):
        compare_semantic_upstream_input_impacts(active, candidate, directly_edited_ids=edited)


@settings(max_examples=24, deadline=None)
@given(st.integers(min_value=1, max_value=8), st.booleans())
def test_generated_version_change_and_direct_edit_are_independent(version, direct_edit):
    active = _stage((room(), sleep()))
    changed = _stage((room(), sleep()), room_version=version)
    entries = compare_semantic_upstream_input_impacts(
        active,
        changed,
        directly_edited_ids=frozenset(("sleep",)) if direct_edit else frozenset(),
    )
    assert bool(entries) is (version != 1 and not direct_edit)
