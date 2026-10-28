"""Validate the core Reaction descriptor labels shipped by Layer 8."""

from collections.abc import Mapping
from types import MappingProxyType

from .room_staging import presentation_name_key

SHIPPED_REACTION_LOCALES = ("en", "it")


def validate_reaction_descriptor_labels(
    descriptor_ids: tuple[str, ...],
    resources: Mapping[str, Mapping[str, str]],
) -> Mapping[str, Mapping[str, str]]:
    """Freeze complete, unique core labels for the registered descriptor IDs.

    The Layer-5 catalog supplies its actual registered IDs. This check belongs
    to core resource loading, not a per-Reaction semantic fingerprint.
    """
    if type(descriptor_ids) is not tuple:
        raise TypeError("Reaction descriptor IDs need an immutable tuple")
    if any(type(identifier) is not str or not identifier for identifier in descriptor_ids):
        raise ValueError("Reaction descriptor IDs must be nonempty and unique")
    if len(descriptor_ids) != len(set(descriptor_ids)):
        raise ValueError("Reaction descriptor IDs must be nonempty and unique")
    if not isinstance(resources, Mapping):
        raise TypeError("Reaction resources need locale mappings")

    frozen: dict[str, Mapping[str, str]] = {}
    for locale in SHIPPED_REACTION_LOCALES:
        entries = resources.get(locale)
        if not isinstance(entries, Mapping):
            raise ValueError("Reaction core locale resource is missing")
        labels: dict[str, str] = {}
        seen: set[str] = set()
        for identifier in descriptor_ids:
            key = f"reaction_descriptor.{identifier}.label"
            label = entries.get(key)
            if type(label) is not str or not label.strip():
                raise ValueError("Reaction descriptor label is missing or empty")
            normalized = presentation_name_key(label, explicit=False)
            if normalized in seen:
                raise ValueError("Reaction descriptor labels collide in a locale")
            seen.add(normalized)
            labels[identifier] = label
        frozen[locale] = MappingProxyType(labels)
    return MappingProxyType(frozen)
