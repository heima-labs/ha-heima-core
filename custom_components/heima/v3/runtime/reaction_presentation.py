"""Stable Reaction composed-name key and effective-subject rendering."""

from collections.abc import Mapping

from ..contracts.location import Location, LocationKey
from .reaction_descriptor_labels import SHIPPED_REACTION_LOCALES
from .room_staging import presentation_name_key, render_effective_name


def reaction_composed_collision_key(
    descriptor_id: str,
    subject: Location,
    *,
    locale: str,
    labels: Mapping[str, Mapping[str, str]],
) -> tuple[str, LocationKey]:
    """Compare stable subject identity, never an HA or display name."""
    if locale not in SHIPPED_REACTION_LOCALES:
        raise ValueError("Reaction locale is not shipped")
    if type(subject) is not Location:
        raise TypeError("Reaction subject needs a Location")
    label = labels[locale][descriptor_id]
    return presentation_name_key(label, explicit=False), subject.key


def render_reaction_name(
    descriptor_id: str,
    *,
    subject_effective_name: str,
    locale: str,
    labels: Mapping[str, Mapping[str, str]],
    display_name: str | None = None,
) -> str:
    """Use the current effective subject name only at presentation time."""
    if locale not in SHIPPED_REACTION_LOCALES:
        raise ValueError("Reaction locale is not shipped")
    if display_name is not None:
        presentation_name_key(display_name, explicit=True)
        return display_name.strip()
    subject_name = render_effective_name(subject_effective_name)
    label = labels[locale][descriptor_id]
    return f"{label} · {subject_name}"
