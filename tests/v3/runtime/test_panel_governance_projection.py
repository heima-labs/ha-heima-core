"""CA4-183/184/190/189 role-filtered governance read behavior."""

import json
from datetime import date
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.panel_governance_projection import project_panel_governance
from custom_components.heima.v3.runtime.reaction_authority import (
    FrozenReactionAuthorityView,
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionIdentity,
    decide_reaction_authority,
)
from custom_components.heima.v3.runtime.startup_runtime import PanelGovernanceSnapshot
from tests.v3.adapters.ha.test_first_start_change_set import _routine_change_set, _stage_routine


def _snapshot(
    *,
    mode="authorized_awaiting_household_consent",
    consent=False,
    authority_ids=("person-1",),
    granted_by="resident-1",
    two=False,
    display_name="Living lights",
):
    base = _stage_routine(_routine_change_set())
    archive = json.loads(base.records[3].definition_bytes)
    first = archive["definitions"][0]
    first["display_name"] = display_name
    ids = [first["reaction_id"]]
    if two:
        second = {**first, "reaction_id": "spare_lights", "display_name": "Spare lights"}
        archive["definitions"].append(second)
        ids.append("spare_lights")
    person = SimpleNamespace(ha_person_id="person-1", household_role="resident")
    guest = SimpleNamespace(ha_person_id="guest-1", household_role="guest")
    active = SimpleNamespace(
        records=(None, None, None, SimpleNamespace(definition_bytes=json.dumps(archive).encode())),
        registry=SimpleNamespace(
            rooms=base.registry.rooms,
            persons=SimpleNamespace(by_user_id={"resident-1": person, "guest-1": guest}),
        ),
        labels=base.labels,
    )
    heads = tuple(
        (
            ReactionIdentity(reaction_id, "generation-1", True),
            ReactionAuthorityState("transition-1", True, consent, granted_by if consent else None),
        )
        for reaction_id in ids
    )
    modes = FrozenReactionAuthorityView(
        tuple((reaction_id, "generation-1", mode) for reaction_id in ids), "layer5", "view"
    )
    return PanelGovernanceSnapshot(active, heads, modes, "authority-1", authority_ids)


@pytest.mark.spec("CA4-190/S1")
@pytest.mark.spec("CA4-190/S3")
@pytest.mark.spec("CA4-190/S5")
def test_admin_gets_exact_promotion_heads_and_authority_staging_base():
    snapshot = _snapshot()
    identity, state = snapshot.heads[0]
    snapshot = PanelGovernanceSnapshot(
        snapshot.active,
        ((identity, ReactionAuthorityState(None, False, False, None)),),
        FrozenReactionAuthorityView(
            ((identity.reaction_id, identity.configuration_generation_id, "notification_only"),),
            "layer5",
            "view",
        ),
        None,
        (),
    )
    overview, todo = project_panel_governance(
        snapshot, ha_user_id="admin", is_admin=True, locale="en"
    )
    assert todo is None
    assert overview["automations"] == [
        {
            "reaction_id": "living_lights",
            "display_name": "Living lights",
            "mode": "notification_only",
            "configuration_generation_id": "generation-1",
            "authority_transition_id": None,
        }
    ]
    assert overview["consent_authority"] == {
        "authority_generation_id": None,
        "person_ids": [],
        "current_grants": [],
    }


@pytest.mark.spec("CA4-190/S2")
def test_promotion_with_the_predecessor_head_is_rejected_after_another_promotion():
    identity = ReactionIdentity("living_lights", "generation-1", True)
    initial = ReactionAuthorityState(None, False, False, None)
    when = EvidenceInstant("2026-11-09T12:00:00.000000+00:00")
    first = ReactionAuthorityRequest(
        "promote", "first", "first", "admin-1", "living_lights", "generation-1", None, None
    )
    result, transition = decide_reaction_authority(
        identity,
        initial,
        first,
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=when,
    )
    assert result.outcome == "applied" and transition is not None
    successor = ReactionAuthorityState(transition.authority_transition_id, True, False, None)
    stale = ReactionAuthorityRequest(
        "promote", "second", "second", "admin-2", "living_lights", "generation-1", None, None
    )
    rejected, later = decide_reaction_authority(
        identity,
        successor,
        stale,
        is_admin=True,
        has_resident_consent_authority=False,
        recorded_when=when,
    )
    assert rejected.rejection_codes == ("stale_precondition",)
    assert later is None


def test_authority_resident_sees_request_then_revoke_preconditions():
    waiting = _snapshot()
    overview, todo = project_panel_governance(
        waiting, ha_user_id="resident-1", is_admin=False, locale="it"
    )
    assert todo == {
        "items": [
            {
                "kind": "consent_request",
                "reaction_id": "living_lights",
                "display_name": "Living lights",
                "configuration_generation_id": "generation-1",
                "authority_transition_id": "transition-1",
            }
        ]
    }
    assert "configuration_generation_id" not in overview["automations"][0]
    granted = _snapshot(mode="automatic", consent=True)
    overview, todo = project_panel_governance(
        granted, ha_user_id="resident-1", is_admin=False, locale="it"
    )
    assert todo == {"items": []}
    assert overview["automations"][0]["configuration_generation_id"] == "generation-1"
    assert overview["automations"][0]["authority_transition_id"] == "transition-1"
    assert "consent_authority" not in overview


@pytest.mark.spec("CA4-190/S4")
@pytest.mark.spec("CA4-190/S8")
def test_admin_grants_are_complete_and_orphaned_actor_is_visible():
    snapshot = _snapshot(mode="automatic", consent=True, two=True)
    overview, _ = project_panel_governance(snapshot, ha_user_id="admin", is_admin=True, locale="en")
    grants = overview["consent_authority"]["current_grants"]
    assert [(item["reaction_id"], item["granted_by_person_id"]) for item in grants] == [
        ("living_lights", "person-1"),
        ("spare_lights", "person-1"),
    ]
    assert grants[0] == {
        "reaction_id": "living_lights",
        "configuration_generation_id": "generation-1",
        "granted_by": "resident-1",
        "granted_by_person_id": "person-1",
    }
    orphan = _snapshot(mode="automatic", consent=True, granted_by="former-resident")
    overview, _ = project_panel_governance(orphan, ha_user_id="admin", is_admin=True, locale="en")
    assert overview["consent_authority"]["current_grants"][0]["granted_by_person_id"] is None
    guest_actor = _snapshot(
        mode="automatic", consent=True, granted_by="guest-1", authority_ids=("guest-1",)
    )
    overview, _ = project_panel_governance(
        guest_actor, ha_user_id="admin", is_admin=True, locale="en"
    )
    assert overview["consent_authority"]["current_grants"][0]["granted_by_person_id"] is None


@pytest.mark.spec("CA4-190/S6")
@pytest.mark.spec("CA4-190/S7")
def test_roles_remain_independent_and_no_role_sees_no_automation_data():
    snapshot = _snapshot(mode="automatic", consent=True)
    resident, todo = project_panel_governance(
        snapshot, ha_user_id="resident-1", is_admin=False, locale="en"
    )
    assert "consent_authority" not in resident
    both, todo_both = project_panel_governance(
        snapshot, ha_user_id="resident-1", is_admin=True, locale="en"
    )
    assert both["consent_authority"]["person_ids"] == ["person-1"]
    assert todo_both == todo
    guest, no_todo = project_panel_governance(
        snapshot, ha_user_id="guest-1", is_admin=False, locale="en"
    )
    assert guest == {} and no_todo is None
    no_authority = _snapshot(authority_ids=())
    resident, todo = project_panel_governance(
        no_authority, ha_user_id="resident-1", is_admin=False, locale="en"
    )
    assert todo == {"items": []}
    assert "configuration_generation_id" not in resident["automations"][0]


def test_unconfigured_admin_sees_initial_authority_sentinel():
    snapshot = PanelGovernanceSnapshot(None, (), None, None, ())
    overview, todo = project_panel_governance(
        snapshot, ha_user_id="admin", is_admin=True, locale="en"
    )
    assert todo is None
    assert overview == {
        "automations": [],
        "consent_authority": {
            "authority_generation_id": None,
            "person_ids": [],
            "current_grants": [],
        },
    }


def test_composed_name_uses_locale_and_room_name_with_fallback():
    snapshot = _snapshot(display_name=None)
    en, _ = project_panel_governance(snapshot, ha_user_id="admin", is_admin=True, locale="en-US")
    it, _ = project_panel_governance(snapshot, ha_user_id="admin", is_admin=True, locale="it-IT")
    fallback, _ = project_panel_governance(
        snapshot, ha_user_id="admin", is_admin=True, locale="de-DE"
    )
    english = en["automations"][0]["display_name"]
    italian = it["automations"][0]["display_name"]
    assert english != italian
    assert english.endswith(" · Living")
    assert italian.endswith(" · Living")
    assert fallback["automations"][0]["display_name"] == english


@pytest.mark.spec("CA4-189/S1")
def test_resident_sees_vacation_state():
    """Resident, planned absence active: overview carries vacation state."""
    snapshot = _snapshot()
    local_date = date(2026, 7, 15)
    overview, _ = project_panel_governance(
        snapshot,
        ha_user_id="resident-1",
        is_admin=False,
        locale="en",
        local_date=local_date,
        ha_latitude=40.0,
        vacation_active=True,
        casa_presence_absent=False,
    )
    assert overview["avatar"]["state"] == "vacation"
    assert overview["avatar"]["season"] == "summer"


@pytest.mark.spec("CA4-189/S3")
def test_non_resident_admin_sees_home_state():
    """Non-resident administrator: sees season's home image."""
    snapshot = _snapshot()
    # Construct a snapshot where the admin is not a resident
    active = snapshot.active
    active_modified = SimpleNamespace(
        records=active.records,
        registry=SimpleNamespace(
            rooms=active.registry.rooms,
            persons=SimpleNamespace(by_user_id={"guest-1": SimpleNamespace(ha_person_id="guest-1", household_role="guest")}),
        ),
        labels=active.labels,
    )
    snapshot_modified = PanelGovernanceSnapshot(
        active_modified,
        snapshot.heads,
        snapshot.modes,
        snapshot.authority_generation_id,
        snapshot.authority_person_ids,
    )
    local_date = date(2026, 7, 15)
    overview, _ = project_panel_governance(
        snapshot_modified,
        ha_user_id="admin",
        is_admin=True,
        locale="en",
        local_date=local_date,
        ha_latitude=40.0,
        vacation_active=True,
        casa_presence_absent=False,
    )
    assert overview["avatar"]["state"] == "home"
    assert overview["avatar"]["season"] == "summer"


@pytest.mark.spec("CA4-189/S4")
def test_no_facts_defaults_to_home_state():
    """No facts available: home state for every viewer."""
    snapshot = _snapshot()
    local_date = date(2026, 7, 15)
    overview, _ = project_panel_governance(
        snapshot,
        ha_user_id="resident-1",
        is_admin=False,
        locale="en",
        local_date=local_date,
        ha_latitude=40.0,
    )
    assert overview["avatar"]["state"] == "home"


@pytest.mark.spec("CA4-189/S6")
def test_southern_hemisphere_shifts_season():
    """Southern hemisphere (negative latitude), July: winter season."""
    snapshot = _snapshot()
    local_date = date(2026, 7, 15)
    overview, _ = project_panel_governance(
        snapshot,
        ha_user_id="resident-1",
        is_admin=False,
        locale="en",
        local_date=local_date,
        ha_latitude=-33.87,
    )
    assert overview["avatar"]["season"] == "winter"


def test_avatar_fallback_when_no_date():
    """When local_date is None, avatar defaults to spring/home."""
    snapshot = _snapshot()
    overview, _ = project_panel_governance(
        snapshot,
        ha_user_id="resident-1",
        is_admin=False,
        locale="en",
        local_date=None,
        ha_latitude=40.0,
    )
    assert overview["avatar"]["state"] == "home"
    assert overview["avatar"]["season"] == "spring"

