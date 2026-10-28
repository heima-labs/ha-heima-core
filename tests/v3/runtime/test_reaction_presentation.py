"""CA4-163/164 composed Reaction presentation uses stable subject identity."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.reaction_descriptor_labels import (
    validate_reaction_descriptor_labels,
)
from custom_components.heima.v3.runtime.reaction_presentation import (
    reaction_composed_collision_key,
    render_reaction_name,
)


def _labels():
    return validate_reaction_descriptor_labels(
        ("shading", "ventilation"),
        {
            "en": {
                "reaction_descriptor.shading.label": "Shading",
                "reaction_descriptor.ventilation.label": "Ventilation",
            },
            "it": {
                "reaction_descriptor.shading.label": "Ombreggiamento",
                "reaction_descriptor.ventilation.label": "Ventilazione",
            },
        },
    )


def test_locale_and_location_determine_composed_key():
    labels = _labels()
    living = Location("room", room_id="living")
    kitchen = Location("room", room_id="kitchen")
    assert reaction_composed_collision_key("shading", living, locale="en", labels=labels) == (
        "shading",
        ("room", "living"),
    )
    assert reaction_composed_collision_key("shading", living, locale="it", labels=labels) == (
        "ombreggiamento",
        ("room", "living"),
    )
    assert reaction_composed_collision_key("shading", kitchen, locale="en", labels=labels) != (
        reaction_composed_collision_key("shading", living, locale="en", labels=labels)
    )
    assert reaction_composed_collision_key("ventilation", living, locale="en", labels=labels) != (
        reaction_composed_collision_key("shading", living, locale="en", labels=labels)
    )


def test_effective_subject_rename_changes_rendering_without_changing_collision_key():
    labels = _labels()
    subject = Location("room", room_id="living")
    key = reaction_composed_collision_key("shading", subject, locale="en", labels=labels)
    assert (
        render_reaction_name(
            "shading", subject_effective_name="Living room", locale="en", labels=labels
        )
        == "Shading · Living room"
    )
    assert (
        render_reaction_name("shading", subject_effective_name="Salon", locale="en", labels=labels)
        == "Shading · Salon"
    )
    assert reaction_composed_collision_key("shading", subject, locale="en", labels=labels) == key
    assert (
        render_reaction_name(
            "shading", subject_effective_name="Soggiorno", locale="it", labels=labels
        )
        == "Ombreggiamento · Soggiorno"
    )


def test_explicit_name_overrides_composition_and_has_exact_length_boundary():
    labels = _labels()
    assert (
        render_reaction_name(
            "shading",
            subject_effective_name="Ignored",
            locale="en",
            labels=labels,
            display_name="  My shade  ",
        )
        == "My shade"
    )
    assert (
        len(
            render_reaction_name(
                "shading",
                subject_effective_name="Ignored",
                locale="en",
                labels=labels,
                display_name="X" * 64,
            )
        )
        == 64
    )
    with pytest.raises(ValueError, match="64"):
        render_reaction_name(
            "shading",
            subject_effective_name="Ignored",
            locale="en",
            labels=labels,
            display_name="X" * 65,
        )


@pytest.mark.parametrize("locale", ["fr", "", "EN"])
def test_unshipped_locale_rejects_both_paths(locale):
    labels = _labels()
    with pytest.raises(ValueError, match="shipped"):
        reaction_composed_collision_key("shading", Location("casa"), locale=locale, labels=labels)
    with pytest.raises(ValueError, match="shipped"):
        render_reaction_name("shading", subject_effective_name="Home", locale=locale, labels=labels)


def test_missing_effective_subject_name_rejects_composed_rendering_only():
    labels = _labels()
    with pytest.raises(ValueError, match="empty"):
        render_reaction_name("shading", subject_effective_name="  ", locale="en", labels=labels)
    assert (
        render_reaction_name(
            "shading",
            subject_effective_name="  ",
            locale="en",
            labels=labels,
            display_name="Named",
        )
        == "Named"
    )


@pytest.mark.parametrize("length", [63, 64, 65])
def test_live_subject_name_is_truncated_after_64_unicode_characters(length):
    assert (
        render_reaction_name(
            "shading", subject_effective_name="X" * length, locale="en", labels=_labels()
        )
        == f"Shading · {'X' * min(length, 64)}"
    )


def test_live_subject_name_normalizes_before_the_64_character_limit():
    assert (
        render_reaction_name(
            "shading", subject_effective_name="X" * 63 + "e\u0301Y", locale="en", labels=_labels()
        )
        == "Shading · " + "X" * 63 + "é"
    )


@settings(max_examples=25, derandomize=True)
@given(st.text(min_size=1).filter(str.strip), st.text(min_size=1).filter(str.strip))
def test_property_live_name_changes_only_rendered_suffix(first, second):
    labels = _labels()
    subject = Location("room", room_id="living")
    key = reaction_composed_collision_key("shading", subject, locale="en", labels=labels)
    one = render_reaction_name("shading", subject_effective_name=first, locale="en", labels=labels)
    two = render_reaction_name("shading", subject_effective_name=second, locale="en", labels=labels)
    assert one == f"Shading · {first.strip()}"
    assert two == f"Shading · {second.strip()}"
    assert reaction_composed_collision_key("shading", subject, locale="en", labels=labels) == key
