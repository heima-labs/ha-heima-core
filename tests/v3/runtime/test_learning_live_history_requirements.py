"""Layer-3 live feature history declarations use Layer-0 exact streams."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    StateBufferStream,
)
from custom_components.heima.v3.runtime.learning_asof_feature_staging import (
    AsOfStateFeature,
    stage_asof_state_features,
)
from custom_components.heima.v3.runtime.learning_causal_sequence_feature_staging import (
    CausalSequenceFeature,
    stage_causal_sequence_features,
)
from custom_components.heima.v3.runtime.learning_fact_slot import FactSlot
from custom_components.heima.v3.runtime.learning_interval_anchor_staging import (
    IntervalAnchor,
    stage_interval_anchor,
)
from custom_components.heima.v3.runtime.learning_live_history_requirements import (
    derive_live_feature_history_requirements,
)
from custom_components.heima.v3.runtime.learning_sample_binding_shape import (
    NoOutcome,
    assemble_sample_binding_shape,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)

ROOM = Location("room", room_id="kitchen")
STATE = FactSlot("presence.room", ROOM)
EVENT = FactSlot("motion.episode", ROOM)
STATE_STREAM = StateBufferStream(state_identity_key(STATE.fact_type, ROOM))
EVENT_STREAM = EventBufferStream(EVENT.fact_type, ROOM)
ROOMS = frozenset(("kitchen",))


def _producers(*, state_owner="state_owner", event_owner="event_owner"):
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim(STATE.fact_type, state_owner, "state"),
            FactTypeClaim(EVENT.fact_type, event_owner, "event"),
        ),
        state_claims=(StaticStateClaim(STATE.fact_type, ROOM, state_owner),),
        event_declarations=(EventProducerDeclaration(EVENT.fact_type, ROOM, event_owner),),
        room_ids=ROOMS,
        zone_ids=frozenset(),
    )


def _binding(*, seconds=60, usage="runtime_resolvable", version=1, with_asof=True):
    producers = _producers()
    sequences = stage_causal_sequence_features(
        (
            CausalSequenceFeature("changes", STATE, True, None, Window(seconds), 3),
            CausalSequenceFeature("events", EVENT, True, None, Window(seconds), 3),
        ),
        producers,
        room_ids=ROOMS,
        zone_ids=frozenset(),
        missing_representation_ids=frozenset(),
        max_sequence_items=3,
    )
    asof = stage_asof_state_features(
        (AsOfStateFeature("current", STATE, True, None),),
        producers,
        room_ids=ROOMS,
        zone_ids=frozenset(),
        missing_representation_ids=frozenset(),
    )
    binding = assemble_sample_binding_shape(
        binding_id="binding",
        version=version,
        anchor=stage_interval_anchor(IntervalAnchor(Window(300))),
        features=(*asof, *sequences) if with_asof else sequences,
        outcome=NoOutcome(),
        usage=usage,
    )
    return binding, producers


def _derive(binding, producers, *, retained=60):
    return derive_live_feature_history_requirements(
        binding,
        producers=producers,
        retained_horizons={STATE_STREAM: Window(retained), EVENT_STREAM: Window(retained)},
    )


def test_live_binding_declares_exact_state_and_event_windows_only():
    binding, producers = _binding()
    result = _derive(binding, producers)
    assert len(result) == 2
    assert tuple(item.requirement.stream for item in result) == (STATE_STREAM, EVENT_STREAM)
    assert tuple(item.requirement.slice_kind for item in result) == (
        "state_timeline",
        "event_occurrences",
    )
    assert tuple(item.owner_id for item in result) == ("state_owner", "event_owner")
    assert all(item.requirement.horizon == Window(60) for item in result)
    assert len({item.requirement.requirement_id for item in result}) == 2
    assert _derive(binding, producers) == result


def test_analysis_binding_declares_no_live_history_reads():
    binding, producers = _binding(usage="analysis_only")
    assert _derive(binding, producers) == ()


def test_insufficient_retention_rejects_live_binding():
    binding, producers = _binding(seconds=60)
    with pytest.raises(ValueError, match="retained horizon"):
        _derive(binding, producers, retained=59)


@pytest.mark.parametrize("changed", ("state", "event"))
def test_changed_producer_owner_rejects_stale_binding(changed):
    binding, _ = _binding()
    changes = {f"{changed}_owner": "new_owner"}
    with pytest.raises(ValueError, match="owner changed"):
        _derive(binding, _producers(**changes))


def test_version_changes_stable_requirement_identity():
    first, producers = _binding(version=1)
    second, _ = _binding(version=2)
    assert (
        _derive(first, producers)[0].requirement.requirement_id
        != _derive(second, producers)[0].requirement.requirement_id
    )


@settings(max_examples=30, derandomize=True)
@given(st.integers(min_value=1, max_value=3600))
def test_positive_window_at_retention_boundary_stages(seconds):
    binding, producers = _binding(seconds=seconds)
    assert tuple(
        item.requirement.horizon.seconds for item in _derive(binding, producers, retained=seconds)
    ) == (float(seconds), float(seconds))
