"""Layer-8 core Reaction labels follow CA4-164 in every shipped locale."""

from copy import deepcopy

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from custom_components.heima.v3.runtime.reaction_descriptor_labels import (
    SHIPPED_REACTION_LOCALES,
    validate_reaction_descriptor_labels,
)


def _resources() -> dict[str, dict[str, str]]:
    return {
        "en": {
            "reaction_descriptor.shading.label": "Shading",
            "reaction_descriptor.ventilation.label": "Ventilation",
        },
        "it": {
            "reaction_descriptor.shading.label": "Ombreggiamento",
            "reaction_descriptor.ventilation.label": "Ventilazione",
        },
    }


IDS = ("shading", "ventilation")


def test_complete_resource_is_frozen_without_touching_unrelated_keys():
    resources = _resources()
    resources["en"]["panel.title"] = "Home"
    labels = validate_reaction_descriptor_labels(IDS, resources)
    assert tuple(labels) == SHIPPED_REACTION_LOCALES
    assert labels["en"] == {"shading": "Shading", "ventilation": "Ventilation"}
    resources["en"]["reaction_descriptor.shading.label"] = "Changed"
    assert labels["en"]["shading"] == "Shading"
    with pytest.raises(TypeError):
        labels["en"]["shading"] = "Changed"  # type: ignore[index]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda r: r.pop("it"), "locale resource"),
        (lambda r: r["it"].pop("reaction_descriptor.shading.label"), "missing or empty"),
        (
            lambda r: r["it"].__setitem__("reaction_descriptor.shading.label", ""),
            "missing or empty",
        ),
        (
            lambda r: r["it"].__setitem__("reaction_descriptor.shading.label", "  "),
            "missing or empty",
        ),
        (lambda r: r["it"].__setitem__("reaction_descriptor.shading.label", 1), "missing or empty"),
        (
            lambda r: r["it"].__setitem__(
                "reaction_descriptor.ventilation.label", " OMBREGGIAMENTO "
            ),
            "collide",
        ),
        (
            lambda r: r["en"].__setitem__("reaction_descriptor.ventilation.label", "Shading"),
            "collide",
        ),
    ],
)
def test_invalid_resource_table(change, message):
    resources = _resources()
    change(resources)
    with pytest.raises(ValueError, match=message):
        validate_reaction_descriptor_labels(IDS, resources)


def test_unicode_nfc_collision_is_rejected_only_within_one_locale():
    resources = _resources()
    resources["it"]["reaction_descriptor.shading.label"] = "Café"
    resources["it"]["reaction_descriptor.ventilation.label"] = "Cafe\u0301"
    with pytest.raises(ValueError, match="collide"):
        validate_reaction_descriptor_labels(IDS, resources)
    resources["it"]["reaction_descriptor.ventilation.label"] = "Ventilazione"
    assert validate_reaction_descriptor_labels(IDS, resources)["it"]["shading"] == "Café"


@pytest.mark.parametrize("ids", [(), ("shading",), IDS])
def test_zero_one_two_descriptor_boundaries(ids):
    labels = validate_reaction_descriptor_labels(ids, _resources())
    assert all(len(labels[locale]) == len(ids) for locale in SHIPPED_REACTION_LOCALES)


@pytest.mark.parametrize("ids", [("shading", "shading"), ("",), (None,), (["shading"],)])
def test_invalid_descriptor_identity_boundaries(ids):
    with pytest.raises(ValueError, match="IDs"):
        validate_reaction_descriptor_labels(ids, _resources())


@settings(max_examples=30, derandomize=True)
@given(st.lists(st.text(min_size=1).filter(str.strip), min_size=1, max_size=8, unique=True))
def test_property_distinct_labels_are_complete_and_freeze_source(labels):
    resources = {locale: {} for locale in SHIPPED_REACTION_LOCALES}
    ids = tuple(f"d{index}" for index in range(len(labels)))
    for locale in SHIPPED_REACTION_LOCALES:
        for identifier, label in zip(ids, labels, strict=True):
            resources[locale][f"reaction_descriptor.{identifier}.label"] = f"{identifier}: {label}"
    baseline = deepcopy(resources)
    frozen = validate_reaction_descriptor_labels(ids, resources)
    assert all(set(frozen[locale]) == set(ids) for locale in SHIPPED_REACTION_LOCALES)
    resources["en"].clear()
    assert frozen["en"][ids[0]] == baseline["en"][f"reaction_descriptor.{ids[0]}.label"]


def test_wrong_outer_shapes_reject():
    with pytest.raises(TypeError):
        validate_reaction_descriptor_labels(["shading"], _resources())  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        validate_reaction_descriptor_labels(IDS, [])  # type: ignore[arg-type]
