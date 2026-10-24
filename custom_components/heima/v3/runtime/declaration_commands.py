"""Pure backend admission for panel household declarations."""

from dataclasses import replace

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.fact_sources import UserActor
from ..contracts.instants import EvidenceInstant, parse_instant
from .declared_context_staging import StagedDeclaredContext
from .guest_stay import DeclaredFactType, HouseholdDeclaration


def _authorized(actor: UserActor) -> None:
    if type(actor) is not UserActor:
        raise TypeError("Household declaration needs an authenticated HA user")
    actor.__post_init__()
    if actor.household_role != "resident" and not actor.ha_admin:
        raise PermissionError("Only residents and HA administrators may declare household context")


def prepare_household_declaration(
    *,
    staged: StagedDeclaredContext,
    actor: UserActor,
    actor_ref: str,
    declaration_id: str,
    fact_type: DeclaredFactType,
    saved_at: EvidenceInstant,
    end: EvidenceInstant | None,
    guest_room_ids: tuple[str, ...] | None,
) -> HouseholdDeclaration:
    """Validate a new declaration; persistence owns id uniqueness and atomic save."""
    if type(staged) is not StagedDeclaredContext:
        raise TypeError("Panel declaration needs staged household context")
    _authorized(actor)
    if type(actor_ref) is not str or not actor_ref:
        raise ValueError("Panel declaration needs the authenticated actor reference")
    canonical_json_bytes(actor_ref)
    parse_instant(saved_at)
    if fact_type == "household.guest_stay":
        rooms = staged.defaults.guest_room_ids if guest_room_ids is None else guest_room_ids
        if type(rooms) is not tuple or any(type(room_id) is not str for room_id in rooms):
            raise ValueError("Guest stay declaration needs immutable Room ids")
        if not set(rooms) <= staged.rooms.room_ids:
            raise ValueError("Guest stay declaration refers to unknown Rooms")
    else:
        rooms = () if guest_room_ids is None else guest_room_ids
    return HouseholdDeclaration(declaration_id, fact_type, saved_at, end, rooms, actor_ref, 1)


def prepare_household_declaration_end(
    declaration: HouseholdDeclaration,
    *,
    actor: UserActor,
    expected_revision: int,
    saved_at: EvidenceInstant,
) -> HouseholdDeclaration:
    """Prepare a revision-checked end; the store commits it atomically."""
    _authorized(actor)
    if type(declaration) is not HouseholdDeclaration:
        raise TypeError("Household end needs a concrete declaration")
    declaration.__post_init__()
    if type(expected_revision) is not int or expected_revision != declaration.revision:
        raise ValueError("Stale household declaration revision")
    parse_instant(saved_at)
    if saved_at <= declaration.start or (
        declaration.end is not None and saved_at >= declaration.end
    ):
        raise ValueError("Household declaration is not active at the save instant")
    return replace(declaration, end=saved_at, revision=declaration.revision + 1)
