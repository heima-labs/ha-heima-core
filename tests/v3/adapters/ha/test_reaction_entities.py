"""Automation-state projection follows committed authority and catalog identity."""

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.adapters.ha import reaction_entities
from custom_components.heima.v3.adapters.ha.reaction_entities import (
    ReactionAutomationFeed,
    automation_state_from_mode,
)
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.reaction_authority import (
    FrozenReactionAuthorityView,
)


def _preview(*, invalidated=()):
    return SimpleNamespace(
        records=(
            None,
            None,
            None,
            SimpleNamespace(
                ref=SimpleNamespace(definition_fingerprint="fp"),
                definition_bytes=json.dumps(
                    {"definitions": [{"reaction_id": "reaction-a", "display_name": None}]}
                ).encode(),
            ),
        ),
        registry=SimpleNamespace(
            rooms=SimpleNamespace(
                by_id={"living": SimpleNamespace(ha_area_id="area", display_name="Living")}
            )
        ),
        producers=SimpleNamespace(manifest=SimpleNamespace(invalidated_dependents=invalidated)),
        current_invalidated=frozenset(invalidated),
    )


def _view(mode, *, fingerprint="fp"):
    return FrozenReactionAuthorityView((("reaction-a", "generation", mode),), fingerprint, "view")


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("notification_only", "trial"),
        ("authorized_awaiting_household_consent", "awaiting_consent"),
        ("automatic", "automatic"),
    ],
)
def test_layer5_modes_map_to_layer8_without_blocked(mode, expected):
    assert automation_state_from_mode(mode) == expected


def test_catalog_rebuild_authority_updates_names_and_invalid(monkeypatch):
    plans = [
        SimpleNamespace(
            reaction_id="reaction-a",
            descriptor_id="routine.actuation_bundle",
            subject=Location("room", room_id="living"),
        )
    ]
    records = []

    def load(record):
        records.append(record)
        return plans

    monkeypatch.setattr(reaction_entities, "load_routine_plans", load)
    feed = ReactionAutomationFeed()
    catalogs, changed = [], []
    feed.listen_catalog(lambda: catalogs.append(tuple(feed.definitions)))
    feed.listen_state(changed.append)
    feed.activate(_preview())
    assert records[-1] is not None
    unique_id = "heima_v3_automation_reaction-a"
    assert feed.states[unique_id] is None
    feed.apply_authority(_view("automatic", fingerprint="old"))
    assert feed.states[unique_id] is None
    feed.apply_authority(_view("notification_only"))
    assert feed.states[unique_id] == "trial"
    feed.apply_authority(_view("authorized_awaiting_household_consent"))
    assert feed.states[unique_id] == "awaiting_consent"
    feed.apply_authority(_view("automatic"))
    assert feed.states[unique_id] == "automatic"
    definition = feed.definitions[unique_id]
    assert definition.room_id == "living"
    assert definition.ha_area_id == "area"
    assert definition.room_display_name == "Living"
    assert (
        feed.translated_name(definition, locale="en", subject_name="Living") == "Lighting · Living"
    )
    assert (
        feed.translated_name(definition, locale="it", subject_name="Soggiorno")
        == "Illuminazione · Soggiorno"
    )
    feed.activate(_preview(invalidated=("layer5:reaction-a",)))
    assert feed.states[unique_id] == "invalid"
    feed.apply_authority(_view("automatic"))
    assert feed.states[unique_id] == "invalid"
    plans.clear()
    feed.activate(_preview())
    assert feed.definitions == {} and feed.states == {}
    assert catalogs[-1] == () and changed.count(unique_id) >= 4


def test_missing_mode_stays_unavailable_and_identical_mode_emits_no_update(monkeypatch):
    monkeypatch.setattr(
        reaction_entities,
        "load_routine_plans",
        lambda _record: [
            SimpleNamespace(
                reaction_id="reaction-a",
                descriptor_id="routine.actuation_bundle",
                subject=Location("room", room_id="living"),
            )
        ],
    )
    feed = ReactionAutomationFeed()
    feed.activate(_preview())
    unique_id = "heima_v3_automation_reaction-a"
    changed = []
    feed.listen_state(changed.append)
    feed.apply_authority(FrozenReactionAuthorityView((), "fp", "empty"))
    assert feed.states[unique_id] is None and changed == []
    feed.apply_authority(_view("automatic"))
    feed.apply_authority(_view("automatic"))
    assert feed.states[unique_id] == "automatic" and changed == [unique_id]


def test_invalid_non_room_reaction_plan_is_rejected(monkeypatch):
    monkeypatch.setattr(
        reaction_entities,
        "load_routine_plans",
        lambda _record: [
            SimpleNamespace(
                reaction_id="bad",
                descriptor_id="routine.actuation_bundle",
                subject=Location("casa"),
            )
        ],
    )
    with pytest.raises(ValueError):
        ReactionAutomationFeed().activate(_preview())


@settings(deadline=None)
@given(
    st.lists(
        st.sampled_from(
            ("notification_only", "authorized_awaiting_household_consent", "automatic")
        ),
        min_size=1,
        max_size=12,
    )
)
def test_authority_mode_sequence_never_fabricates_blocked(modes):
    plans = [
        SimpleNamespace(
            reaction_id="reaction-a",
            descriptor_id="routine.actuation_bundle",
            subject=Location("room", room_id="living"),
        )
    ]
    with patch.object(reaction_entities, "load_routine_plans", return_value=plans):
        feed = ReactionAutomationFeed()
        feed.activate(_preview())
        for mode in modes:
            feed.apply_authority(_view(mode))
            assert "blocked" not in feed.states.values()
        assert feed.states["heima_v3_automation_reaction-a"] == automation_state_from_mode(
            modes[-1]
        )
