"""Layer-0 §4.1 exact buffer stream horizon composition."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.fact_types import FactTypeClaim
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime.buffer_requirement_staging import (
    BufferRequirement,
    StagedBufferHorizons,
    stage_buffer_requirements,
)
from custom_components.heima.v3.runtime.event_buffer import EventOccurrenceBuffer
from custom_components.heima.v3.runtime.history_view_requirement_staging import (
    EventBufferStream,
    HistoryViewRequirement,
    StateBufferStream,
    stage_history_view_requirements,
)
from custom_components.heima.v3.runtime.producer_staging import (
    EventProducerDeclaration,
    StaticStateClaim,
    compose_fact_producers,
)
from custom_components.heima.v3.runtime.state_buffer import StateTransitionBuffer

ROOM_A = Location("room", room_id="a")
ROOM_B = Location("room", room_id="b")
STATE_A_KEY = state_identity_key("presence.room", ROOM_A)
STATE_B_KEY = state_identity_key("presence.room", ROOM_B)
STATE_A = StateBufferStream(STATE_A_KEY)
STATE_B = StateBufferStream(STATE_B_KEY)
EVENT_A = EventBufferStream("motion.episode", ROOM_A)
EVENT_B = EventBufferStream("motion.episode", ROOM_B)


def _producers():
    return compose_fact_producers(
        type_claims=(
            FactTypeClaim("presence.room", "state_owner", "state"),
            FactTypeClaim("motion.episode", "event_owner", "event"),
        ),
        state_claims=(
            StaticStateClaim("presence.room", ROOM_A, "state_owner"),
            StaticStateClaim("presence.room", ROOM_B, "state_owner"),
        ),
        event_declarations=(EventProducerDeclaration("motion.episode", ROOM_A, "event_owner"),),
        room_ids=frozenset(("a", "b")),
        zone_ids=frozenset(),
    )


def test_default_covers_every_registered_stream_and_adapters_share_it():
    plan = stage_buffer_requirements((), _producers())
    assert plan.all_horizons == {STATE_A: Window(900), STATE_B: Window(900), EVENT_A: Window(900)}
    assert StateTransitionBuffer(plan.state_horizons).effective_horizon(STATE_A_KEY) == Window(900)
    assert EventOccurrenceBuffer(plan.event_horizons).effective_horizon(EVENT_A) == Window(900)
    assert (
        stage_history_view_requirements(
            (HistoryViewRequirement("live", EVENT_A, Window(900), "event_occurrences"),),
            producers=_producers(),
            retained_horizons=plan.all_horizons,
        )[0].owner_id
        == "event_owner"
    )


def test_per_stream_max_without_spilling_to_sibling_location_or_kind():
    plan = stage_buffer_requirements(
        (
            BufferRequirement(STATE_A, Window(3600)),
            BufferRequirement(STATE_A, Window(1800)),
            BufferRequirement(EVENT_A, Window(7200)),
        ),
        _producers(),
    )
    assert plan.all_horizons == {STATE_A: Window(3600), STATE_B: Window(900), EVENT_A: Window(7200)}
    with pytest.raises(TypeError):
        plan.all_horizons[STATE_A] = Window(1)


@pytest.mark.parametrize(
    "stream",
    (
        EventBufferStream("motion.episode", ROOM_B),
        StateBufferStream(state_identity_key("missing.state", ROOM_A)),
    ),
)
def test_unregistered_exact_stream_rejected(stream):
    with pytest.raises(ValueError, match="exact producer"):
        stage_buffer_requirements((BufferRequirement(stream, Window(60)),), _producers())


def test_invalid_requirement_shape_and_result_constructor():
    with pytest.raises(TypeError):
        BufferRequirement("event", Window(1))
    with pytest.raises(TypeError):
        BufferRequirement(EVENT_A, 900)
    with pytest.raises(TypeError):
        stage_buffer_requirements([BufferRequirement(EVENT_A, Window(1))], _producers())
    with pytest.raises(TypeError):
        stage_buffer_requirements(("event",), _producers())
    with pytest.raises(TypeError, match="Compose"):
        StagedBufferHorizons({}, {}, {})


@settings(max_examples=30, derandomize=True)
@given(st.integers(min_value=1, max_value=100_000), st.integers(min_value=1, max_value=100_000))
def test_property_multiple_requests_take_default_or_largest(first, second):
    plan = stage_buffer_requirements(
        (BufferRequirement(STATE_A, Window(first)), BufferRequirement(STATE_A, Window(second))),
        _producers(),
    )
    assert plan.all_horizons[STATE_A] == Window(max(900, first, second))
    assert plan.all_horizons[STATE_B] == Window(900)
