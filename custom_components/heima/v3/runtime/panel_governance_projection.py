"""Role-filtered Layer-8 governance reads from one committed snapshot."""

import json
from collections.abc import Mapping
from typing import cast

from ..storage.read_composed_generation import StoredLayerDefinition
from .ha_inventory_snapshot import ReconciliationHold
from .house_avatar import AvatarState, Season
from .layer2_record import layer2_objects, read_layer2_record
from .reaction_presentation import render_reaction_name
from .reconciliation_hold_entry import reconciliation_hold_entry
from .room_staging import presentation_name_key
from .startup_runtime import PanelGovernanceSnapshot


def project_panel_governance(
    snapshot: PanelGovernanceSnapshot,
    *,
    ha_user_id: str,
    is_admin: bool,
    locale: str,
    avatar_state: AvatarState,
    season: Season,
    hold_names: Mapping[str, str] | None = None,
) -> tuple[dict[str, object], dict[str, object] | None]:
    """Return overview and the resident's consent-request items, with no client role input."""
    active = snapshot.active
    person = None if active is None else active.registry.persons.by_user_id.get(ha_user_id)
    is_resident = person is not None and person.household_role == "resident"
    has_authority = (
        person is not None
        and person.household_role == "resident"
        and person.ha_person_id in snapshot.authority_person_ids
    )
    todo: dict[str, object] | None = {"items": []} if is_resident else None
    # Layer 8 §5.5: only a resident sees the selected state; every other viewer sees `home`.
    avatar = {"state": avatar_state if is_resident else "home", "season": season}
    if not (is_admin or is_resident):
        return {"avatar": avatar}, todo
    overview: dict[str, object] = {"avatar": avatar, "automations": []}
    if is_admin:
        overview["consent_authority"] = {
            "authority_generation_id": snapshot.authority_generation_id,
            "person_ids": list(snapshot.authority_person_ids),
            "current_grants": [],
        }
    if active is None:
        return overview, todo
    if is_admin:
        holds = cast(
            tuple[ReconciliationHold, ...],
            layer2_objects(
                read_layer2_record(cast(StoredLayerDefinition, active.records[0])),
                "reconciliation_hold",
            ),
        )
        overview["pending_items"] = [
            {
                **reconciliation_hold_entry(hold),
                "kind": "reconciliation_hold",
                "effective_name": (hold_names or {}).get(hold.object_id, hold.object_id),
                "held_addition": hold.held_definition is None,
            }
            for hold in holds
        ]
    assert snapshot.modes is not None
    modes = {reaction_id: mode for reaction_id, _, mode in snapshot.modes.active_modes}
    heads = {identity.reaction_id: (identity, state) for identity, state in snapshot.heads}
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
            "group_label": raw.get("group_label"),
            "group_key": presentation_name_key(
                raw["group_label"], explicit=True, path="/group_label"
            )
            if raw.get("group_label") is not None
            else None,
            "mode": modes[reaction_id],
        }
        if is_admin or (has_authority and state.household_consent is True):
            item["configuration_generation_id"] = identity.configuration_generation_id
            item["authority_transition_id"] = state.authority_transition_id
        cast(list[dict[str, object]], overview["automations"]).append(item)
        if has_authority and modes[reaction_id] == "authorized_awaiting_household_consent":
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
                    "granted_by_person_id": authority_users.get(state.consent_granted_by),
                }
            )
    return overview, todo
