"""Role-filtered Layer-8 governance reads from one committed snapshot."""

import json
from datetime import date
from typing import cast

from .house_avatar import select_avatar_state, meteorological_season
from .reaction_presentation import render_reaction_name
from .startup_runtime import PanelGovernanceSnapshot


def project_panel_governance(
    snapshot: PanelGovernanceSnapshot,
    *,
    ha_user_id: str,
    is_admin: bool,
    locale: str,
    local_date: date | None = None,
    ha_latitude: float | None = None,
    casa_presence_absent: bool = False,
    vacation_active: bool = False,
    guest_active: bool = False,
    activity_sleeping: bool = False,
    activity_working: bool = False,
    activity_relax: bool = False,
) -> tuple[dict[str, object], dict[str, object] | None]:
    """Return overview and the resident's consent-request items, with no client role input."""
    active = snapshot.active
    person = (
        None if active is None else active.registry.persons.by_user_id.get(ha_user_id)
    )
    is_resident = person is not None and person.household_role == "resident"
    has_authority = (
        person is not None
        and person.household_role == "resident"
        and person.ha_person_id in snapshot.authority_person_ids
    )
    todo: dict[str, object] | None = {"items": []} if is_resident else None
    if not (is_admin or is_resident):
        return {}, todo
    overview: dict[str, object] = {"automations": []}
    if is_admin:
        overview["consent_authority"] = {
            "authority_generation_id": snapshot.authority_generation_id,
            "person_ids": list(snapshot.authority_person_ids),
            "current_grants": [],
        }
    if active is None:
        return overview, todo
    assert snapshot.modes is not None
    modes = {reaction_id: mode for reaction_id, _, mode in snapshot.modes.active_modes}
    heads = {
        identity.reaction_id: (identity, state) for identity, state in snapshot.heads
    }
    authority_users = {
        user_id: linked.ha_person_id
        for user_id, linked in active.registry.persons.by_user_id.items()
        if linked.ha_person_id in snapshot.authority_person_ids
        and linked.household_role == "resident"
    }
    labels = active.labels
    language = locale.split("-")[0] if locale.split("-")[0] in labels else "en"
    archive = json.loads(active.records[3].definition_bytes)
    for raw in archive["definitions"]:
        reaction_id = cast(str, raw["reaction_id"])
        identity, state = heads[reaction_id]
        configuration = raw["configuration"]
        room_id = configuration["subject"]["room_id"]
        room = active.registry.rooms.by_id[room_id]
        name = render_reaction_name(
            configuration["reaction_descriptor_id"],
            subject_effective_name=room.display_name or room.room_id,
            locale=language,
            labels=labels,
            display_name=raw.get("display_name"),
        )
        item: dict[str, object] = {
            "reaction_id": reaction_id,
            "display_name": name,
            "mode": modes[reaction_id],
        }
        if is_admin or (has_authority and state.household_consent is True):
            item["configuration_generation_id"] = identity.configuration_generation_id
            item["authority_transition_id"] = state.authority_transition_id
        cast(list[dict[str, object]], overview["automations"]).append(item)
        if (
            has_authority
            and modes[reaction_id] == "authorized_awaiting_household_consent"
        ):
            assert todo is not None
            cast(list[dict[str, object]], todo["items"]).append(
                {
                    "kind": "consent_request",
                    "reaction_id": reaction_id,
                    "display_name": name,
                    "configuration_generation_id": identity.configuration_generation_id,
                    "authority_transition_id": state.authority_transition_id,
                }
            )
        if is_admin and state.household_consent is True:
            assert state.consent_granted_by is not None
            authority = cast(dict[str, object], overview["consent_authority"])
            cast(list[dict[str, object]], authority["current_grants"]).append(
                {
                    "reaction_id": reaction_id,
                    "configuration_generation_id": identity.configuration_generation_id,
                    "granted_by": state.consent_granted_by,
                    "granted_by_person_id": authority_users.get(
                        state.consent_granted_by
                    ),
                }
            )
    # Compute house avatar state and season (CA4-189).
    # Residents and resident-administrators see the selected state;
    # every other viewer sees the season's "home" image.
    avatar_state = "home"
    if local_date is not None:
        avatar_state = select_avatar_state(
            vacation_active=vacation_active,
            casa_presence_absent=casa_presence_absent,
            guest_active=guest_active,
            activity_sleeping=activity_sleeping,
            activity_working=activity_working,
            activity_relax=activity_relax,
        )
    avatar_season = "spring"
    if local_date is not None:
        avatar_season = meteorological_season(local_date, ha_latitude)
    overview["avatar"] = {
        "state": avatar_state if is_resident else "home",
        "season": avatar_season,
    }
    return overview, todo
