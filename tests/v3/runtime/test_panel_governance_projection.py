"""CA4-183/184/189/190 role-filtered governance read behavior."""

import json
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime import panel_governance_projection
from custom_components.heima.v3.runtime.ha_inventory_snapshot import ReconciliationHold
from custom_components.heima.v3.runtime.reaction_authority import (
    FrozenReactionAuthorityView,
    ReactionAuthorityRequest,
    ReactionAuthorityState,
    ReactionIdentity,
    decide_reaction_authority,
)
from custom_components.heima.v3.runtime.startup_runtime import PanelGovernanceSnapshot
from tests.v3.support.first_start_builders import routine_change_set, stage_routine

HOME_AVATAR = {"state": "home", "season": "winter"}


def project_panel_governance(snapshot, *, avatar_state="home", season="winter", **kwargs):
    return panel_governance_projection.project_panel_governance(
        snapshot, avatar_state=avatar_state, season=season, **kwargs
    )


def _snapshot(
    *,
    mode="authorized_awaiting_household_consent",
    consent=False,
    authority_ids=("person-1",),
    granted_by="resident-1",
    two=False,
    display_name="Living lights",
):
    base = stage_routine(routine_change_set())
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
        records=(
            base.records[0],
            None,
            None,
            SimpleNamespace(definition_bytes=json.dumps(archive).encode()),
        ),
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


def test_admin_overview_lists_each_active_hold_with_edit_identity(monkeypatch):
    snapshot = _snapshot()
    holds = (
        ReconciliationHold("room", "living", None, "staging_error", ()),
        ReconciliationHold("room", "study", {"room_id": "study"}, "staging_error", ()),
    )
    monkeypatch.setattr(
        panel_governance_projection,
        "read_layer2_record",
        lambda _archive: None,
    )
    monkeypatch.setattr(panel_governance_projection, "layer2_objects", lambda _record, _kind: holds)
    overview, _ = project_panel_governance(
        snapshot,
        ha_user_id="admin",
        is_admin=True,
        locale="en",
        hold_names={"living": "Living Room", "study": "Study"},
    )
    items = overview["pending_items"]
    assert [
        (item["object_id"], item["effective_name"], item["held_addition"]) for item in items
    ] == [("room:living", "Living Room", True), ("room:study", "Study", False)]
    assert all(
        item["object_kind"] == "reconciliation_hold" and item["fingerprint"] and item["definition"]
        for item in items
    )
    resident, _ = project_panel_governance(
        snapshot, ha_user_id="resident-1", is_admin=False, locale="en"
    )
    assert "pending_items" not in resident


@pytest.mark.parametrize(
    ("names", "expected"),
    [(None, "living"), ({"living": "Living Room"}, "Living Room")],
)
def test_hold_name_falls_back_to_id(monkeypatch, names, expected):
    monkeypatch.setattr(
        panel_governance_projection,
        "read_layer2_record",
        lambda _archive: None,
    )
    monkeypatch.setattr(
        panel_governance_projection,
        "layer2_objects",
        lambda _record, _kind: (ReconciliationHold("room", "living", None, "staging_error", ()),),
    )
    overview, _ = project_panel_governance(
        _snapshot(), ha_user_id="admin", is_admin=True, locale="en", hold_names=names
    )
    assert overview["pending_items"][0]["effective_name"] == expected


@pytest.mark.spec("CA4-219/S4")
def test_overview_exposes_catalog_group_label_and_backend_comparison_key():
    snapshot = _snapshot(two=True)
    archive = json.loads(snapshot.active.records[3].definition_bytes)
    archive["definitions"][0]["group_label"] = " Café "
    archive["definitions"][1]["group_label"] = "CAFE\u0301"
    snapshot.active.records[3].definition_bytes = json.dumps(archive).encode()
    overview, _ = project_panel_governance(
        snapshot, ha_user_id="resident-1", is_admin=False, locale="en"
    )
    assert [item["group_label"] for item in overview["automations"]] == [" Café ", "CAFE\u0301"]
    assert [item["group_key"] for item in overview["automations"]] == ["café", "café"]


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
            "group_label": None,
            "group_key": None,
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
    assert guest == {"avatar": HOME_AVATAR} and no_todo is None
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
        "avatar": HOME_AVATAR,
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
@pytest.mark.spec("CA4-189/S3")
@pytest.mark.spec("CA4-249/S5")
def test_only_a_resident_sees_the_selected_avatar_state():
    snapshot = _snapshot(mode="automatic", consent=True)
    unconfigured = PanelGovernanceSnapshot(None, (), None, None, ())

    def avatar(source, user_id, is_admin):
        overview, _ = project_panel_governance(
            source,
            ha_user_id=user_id,
            is_admin=is_admin,
            locale="en",
            avatar_state="vacation",
            season="summer",
        )
        return overview["avatar"]

    selected = {"state": "vacation", "season": "summer"}
    home = {"state": "home", "season": "summer"}
    assert avatar(snapshot, "resident-1", False) == selected
    assert avatar(snapshot, "resident-1", True) == selected
    assert avatar(snapshot, "admin", True) == home
    assert avatar(snapshot, "guest-1", False) == home
    assert avatar(unconfigured, "admin", True) == home
    assert avatar(unconfigured, "nobody", False) == home
