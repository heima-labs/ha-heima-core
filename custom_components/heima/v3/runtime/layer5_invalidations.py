"""One conversion of canonical Layer-5 consumer ids to typed owner ids."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Layer5Invalidations:
    reactions: frozenset[str]
    guard_profiles: frozenset[str]


def layer5_invalidations(ids: frozenset[str] | tuple[str, ...]) -> Layer5Invalidations:
    """Ignore other layers and keep Reaction/profile namespaces distinct."""
    reactions: set[str] = set()
    profiles: set[str] = set()
    for identifier in ids:
        if identifier.startswith("layer5:guard_profile:"):
            profiles.add(identifier.removeprefix("layer5:guard_profile:"))
        elif identifier.startswith("layer5:"):
            reactions.add(identifier.removeprefix("layer5:"))
    return Layer5Invalidations(frozenset(reactions), frozenset(profiles))
