"""Atomic Reaction authority and household consent ledger behavior."""

from dataclasses import replace
from sqlite3 import connect
from types import SimpleNamespace

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.reaction_authority import (
    ConsentAuthorityRequest,
    ReactionAuthorityRequest,
)
from custom_components.heima.v3.storage.sqlite_reaction_governance import (
    WriteConsentAuthority,
    WriteReactionAuthority,
    append_initial_reactions,
    prepare_reaction_governance_schema,
    read_consent_authority,
    read_consent_authority_for_user,
    read_reaction_authority,
)

WHEN = EvidenceInstant("2026-10-30T12:00:00.000000+00:00")
LINKS = (("person-1", "resident-1"),)


def _database():
    connection = connect(":memory:")
    connection.execute("PRAGMA foreign_keys=ON")
    prepare_reaction_governance_schema(connection)
    connection.execute(
        "INSERT INTO reaction_roots_v1 VALUES (?, ?, ?, ?)",
        ("reaction-1", "generation-1", "admin-1", WHEN),
    )
    connection.execute(
        "INSERT INTO reaction_configurations_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "generation-1",
            "reaction-1",
            0,
            "routine.actuation_bundle",
            "1",
            "fingerprint",
            "plan",
            "admin-1",
            WHEN,
        ),
    )
    return connection


def _authority(command, operation, actor, head=None, consent=None):
    return ReactionAuthorityRequest(
        command,
        operation,
        "correlation-1",
        actor,
        "reaction-1",
        "generation-1",
        head,
        consent,
    )


def _stage(connection, operation, ids, expected=None, dispositions=()):
    request = ConsentAuthorityRequest(
        operation, "correlation-1", "admin-1", expected, ids, dispositions
    )
    return WriteConsentAuthority(request, True, frozenset({"person-1"}), LINKS, WHEN)(
        connection
    )


def test_promotion_consent_disable_replay_and_stale_head():
    connection = _database()
    authority, changed = _stage(connection, "stage-1", ("person-1",))
    assert changed and authority.outcome == "applied"
    promote = _authority("promote", "promote-1", "admin-1")
    result, changed = WriteReactionAuthority(promote, True, LINKS, WHEN)(connection)
    assert changed and result.outcome == "applied"
    assert read_reaction_authority(connection, "reaction-1").household_consent is False
    replay, changed = WriteReactionAuthority(promote, True, LINKS, WHEN)(connection)
    assert not changed and replay.outcome == "idempotent_replay"
    conflict, changed = WriteReactionAuthority(
        replace(promote, actor_ref="other"), True, LINKS, WHEN
    )(connection)
    assert not changed and conflict.rejection_codes == ("operation_id_conflict",)
    assert conflict.command_id == "promote_reaction_automatic_action"
    stale, changed = WriteReactionAuthority(
        _authority("set_consent", "consent-stale", "resident-1", consent=True),
        False,
        LINKS,
        WHEN,
    )(connection)
    assert changed and stale.rejection_codes == ("stale_precondition",)
    grant = _authority(
        "set_consent", "consent-1", "resident-1", result.resulting_ref, True
    )
    consent, changed = WriteReactionAuthority(grant, False, LINKS, WHEN)(connection)
    assert changed and consent.outcome == "applied"
    assert read_reaction_authority(connection, "reaction-1").household_consent is True
    disable = _authority("disable", "disable-1", "admin-1", consent.resulting_ref)
    disabled, changed = WriteReactionAuthority(disable, True, LINKS, WHEN)(connection)
    assert changed and disabled.outcome == "applied"
    assert not read_reaction_authority(
        connection, "reaction-1"
    ).administrative_action_authorized
    assert connection.execute(
        "SELECT COUNT(*) FROM reaction_authority_transitions_v1"
    ).fetchone() == (3,)


def test_removing_consent_authority_requires_exact_disposition_and_revokes():
    connection = _database()
    stage, _ = _stage(connection, "stage-1", ("person-1",))
    promoted, _ = WriteReactionAuthority(
        _authority("promote", "promote-1", "admin-1"), True, LINKS, WHEN
    )(connection)
    granted, _ = WriteReactionAuthority(
        _authority(
            "set_consent", "grant-1", "resident-1", promoted.resulting_ref, True
        ),
        False,
        LINKS,
        WHEN,
    )(connection)
    missing, _ = _stage(connection, "stage-2", (), stage.resulting_ref)
    assert missing.rejection_codes == ("consent_disposition_incomplete",)
    assert read_reaction_authority(connection, "reaction-1").household_consent is True
    extra, _ = _stage(
        connection,
        "stage-3",
        (),
        stage.resulting_ref,
        (("other", "resident-1", "revoke_current_consent"),),
    )
    assert extra.rejection_codes == ("consent_disposition_incomplete",)
    removed, _ = _stage(
        connection,
        "stage-4",
        (),
        stage.resulting_ref,
        (("reaction-1", "resident-1", "revoke_current_consent"),),
    )
    assert removed.outcome == "applied"
    state = read_reaction_authority(connection, "reaction-1")
    assert state.household_consent is False
    assert state.administrative_action_authorized is True
    assert state.consent_granted_by is None
    assert state.authority_transition_id != granted.resulting_ref
    assert connection.execute(
        "SELECT COUNT(*) FROM household_consent_dispositions_v1"
    ).fetchone() == (1,)


def test_new_configuration_does_not_inherit_authority():
    connection = _database()
    promoted, _ = WriteReactionAuthority(
        _authority("promote", "promote-1", "admin-1"), True, LINKS, WHEN
    )(connection)
    assert promoted.outcome == "applied"
    connection.execute(
        "INSERT INTO reaction_configurations_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "generation-2",
            "reaction-1",
            1,
            "routine.actuation_bundle",
            "1",
            "fingerprint-2",
            "plan-2",
            "admin-1",
            WHEN,
        ),
    )
    state = read_reaction_authority(connection, "reaction-1")
    assert state.authority_transition_id is None
    assert not state.administrative_action_authorized
    assert state.household_consent is False


def test_initial_reaction_root_and_guard_are_persisted_together():
    connection = connect(":memory:")
    connection.execute("PRAGMA foreign_keys=ON")
    prepare_reaction_governance_schema(connection)
    archive = {
        "guard_profiles": [
            {"guard_profile_id": "guard-1", "definition": {"scope": "casa"}},
            {"guard_profile_id": "guard-2", "definition": {"scope": "room"}},
        ],
        "definitions": [
            {
                "reaction_id": "reaction-1",
                "configuration": {
                    "reaction_descriptor_id": "routine.actuation_bundle",
                    "reaction_descriptor_version": "1",
                    "subject": {"scope": "room", "room_id": "room-1"},
                },
                "plan_fingerprint": "plan-1",
            },
            {
                "reaction_id": "reaction-2",
                "configuration": {
                    "reaction_descriptor_id": "routine.actuation_bundle",
                    "reaction_descriptor_version": "1",
                    "subject": {"scope": "room", "room_id": "room-2"},
                },
                "plan_fingerprint": "plan-2",
            },
        ],
    }
    append_initial_reactions(
        connection,
        SimpleNamespace(actor_ref="admin-1", effective_at=WHEN),
        SimpleNamespace(definition_bytes=canonical_json_bytes(archive)),
    )
    roots = connection.execute(
        "SELECT reaction_id, created_by, initial_configuration_generation_id "
        "FROM reaction_roots_v1 ORDER BY reaction_id"
    ).fetchall()
    assert [row[:2] for row in roots] == [
        ("reaction-1", "admin-1"),
        ("reaction-2", "admin-1"),
    ]
    assert roots[0][2] != roots[1][2]
    assert all(row[2].startswith("reaction-config-") for row in roots)
    configurations = connection.execute(
        "SELECT generation_index, reaction_descriptor_id, plan_fingerprint, staged_by "
        "FROM reaction_configurations_v1 ORDER BY reaction_id"
    ).fetchall()
    assert configurations == [
        (0, "routine.actuation_bundle", "plan-1", "admin-1"),
        (0, "routine.actuation_bundle", "plan-2", "admin-1"),
    ]
    fingerprints = connection.execute(
        "SELECT definition_fingerprint FROM reaction_configurations_v1 ORDER BY reaction_id"
    ).fetchall()
    assert fingerprints[0][0] != fingerprints[1][0]
    guards = connection.execute(
        "SELECT guard_profile_generation_id, definition_fingerprint, generation_index, staged_by "
        "FROM reaction_guard_profiles_v1 ORDER BY guard_profile_id"
    ).fetchall()
    assert len(guards) == 2
    assert guards[0][0] != guards[1][0]
    assert guards[0][1] != guards[1][1]
    assert [row[2:] for row in guards] == [(0, "admin-1"), (0, "admin-1")]


def test_noop_consent_authority_and_unauthorized_user_change_no_history():
    connection = _database()
    stage, _ = _stage(connection, "stage-1", ("person-1",))
    noop, _ = _stage(connection, "stage-2", ("person-1",), stage.resulting_ref)
    assert noop.rejection_codes == ("validation_failed",)
    grant = _authority("set_consent", "consent-1", "admin-1", consent=True)
    denied, _ = WriteReactionAuthority(grant, True, LINKS, WHEN)(connection)
    assert denied.rejection_codes == ("actor_unauthorized",)
    assert connection.execute(
        "SELECT COUNT(*) FROM household_consent_authority_v1"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT COUNT(*) FROM reaction_authority_transitions_v1"
    ).fetchone() == (0,)


def test_authority_list_validation_and_idempotent_result_shape():
    connection = _database()
    original, changed = _stage(connection, "stage-1", ("person-1",))
    assert changed and original.resulting_ref is not None
    exact, changed = _stage(connection, "stage-1", ("person-1",))
    assert not changed
    assert exact.operation_id == "stage-1"
    assert exact.command_id == "stage_household_consent_authority"
    assert exact.outcome == "idempotent_replay"
    assert exact.rejection_codes == exact.readiness_codes == ()
    assert exact.resulting_ref == original.resulting_ref
    conflict, changed = _stage(connection, "stage-1", ())
    assert not changed
    assert conflict.operation_id == "stage-1"
    assert conflict.command_id == "stage_household_consent_authority"
    assert conflict.outcome == "rejected"
    assert conflict.rejection_codes == ("operation_id_conflict",)
    assert conflict.readiness_codes == () and conflict.resulting_ref is None
    assert read_consent_authority(connection) == (original.resulting_ref, ("person-1",))
    for number, ids in enumerate(
        (("person-1", "person-1"), ("person-2",), ("person-2", "person-1")), start=2
    ):
        rejected, _ = _stage(connection, f"stage-{number}", ids, original.resulting_ref)
        assert rejected.rejection_codes == ("validation_failed",)
    assert connection.execute(
        "SELECT COUNT(*) FROM household_consent_authority_v1"
    ).fetchone() == (1,)


def test_only_linked_resident_in_current_authority_can_grant():
    connection = _database()
    assert not read_consent_authority_for_user(connection, "resident-1", LINKS)
    stage, _ = _stage(connection, "stage-1", ("person-1",))
    assert stage.outcome == "applied"
    assert read_consent_authority_for_user(connection, "resident-1", LINKS)
    assert not read_consent_authority_for_user(connection, "admin-1", LINKS)
    assert not read_consent_authority_for_user(
        connection, "resident-1", (("person-2", "resident-1"),)
    )


def test_rejected_operation_replays_original_rejection_and_stale_precondition():
    connection = _database()
    request = ConsentAuthorityRequest(
        "op-1", "corr-1", "guest-1", None, ("person-1",), ()
    )
    denied, changed = WriteConsentAuthority(
        request, False, frozenset({"person-1"}), LINKS, WHEN
    )(connection)
    assert changed
    assert denied.operation_id == "op-1"
    assert denied.command_id == "stage_household_consent_authority"
    assert denied.outcome == "rejected"
    assert denied.rejection_codes == ("actor_unauthorized",)
    assert denied.readiness_codes == () and denied.resulting_ref is None
    replay, changed = WriteConsentAuthority(
        request, False, frozenset({"person-1"}), LINKS, WHEN
    )(connection)
    assert not changed and replay == denied
    stale, changed = _stage(connection, "stage-stale", ("person-1",), "old-generation")
    assert changed
    assert stale.command_id == "stage_household_consent_authority"
    assert stale.outcome == "rejected"
    assert stale.rejection_codes == ("stale_precondition",)
    assert stale.resulting_ref is None


def test_consent_authority_requires_each_identity_field():
    connection = _database()
    base = ConsentAuthorityRequest("op-1", "corr-1", "admin-1", None, ("person-1",), ())
    for field in ("operation_id", "correlation_id", "actor_ref"):
        request = replace(base, operation_id="op-" + field)
        request = replace(request, **{field: ""})
        result, _ = WriteConsentAuthority(
            request, True, frozenset({"person-1"}), LINKS, WHEN
        )(connection)
        assert result.rejection_codes == ("validation_failed",)
    assert read_consent_authority(connection) == (None, ())


def test_retain_disposition_audits_grant_and_preserves_projection():
    connection = _database()
    stage, _ = _stage(connection, "stage-1", ("person-1",))
    promoted, _ = WriteReactionAuthority(
        _authority("promote", "promote-1", "admin-1"), True, LINKS, WHEN
    )(connection)
    granted, _ = WriteReactionAuthority(
        _authority(
            "set_consent", "grant-1", "resident-1", promoted.resulting_ref, True
        ),
        False,
        LINKS,
        WHEN,
    )(connection)
    assert granted.outcome == "applied"
    noop, _ = _stage(connection, "stage-noop", ("person-1",), stage.resulting_ref)
    assert noop.rejection_codes == ("validation_failed",)
    retained, _ = _stage(
        connection,
        "stage-2",
        (),
        stage.resulting_ref,
        (("reaction-1", "resident-1", "retain_current_consent"),),
    )
    assert retained.outcome == "applied"
    state = read_reaction_authority(connection, "reaction-1")
    assert state.household_consent is True
    assert state.consent_granted_by == "resident-1"
    assert state.authority_transition_id == granted.resulting_ref
    audit = connection.execute(
        "SELECT disposition FROM household_consent_dispositions_v1"
    ).fetchone()
    assert audit == ("retain_current_consent",)
    dispositions_bytes = connection.execute(
        "SELECT dispositions_bytes FROM household_consent_authority_v1 "
        "ORDER BY sequence DESC LIMIT 1"
    ).fetchone()[0]
    assert dispositions_bytes == canonical_json_bytes(
        (("reaction-1", "resident-1", "retain_current_consent"),)
    )
    assert not read_consent_authority_for_user(connection, "resident-1", LINKS)


def test_descriptor_without_consent_gate_stores_null_consent():
    connection = _database()
    connection.execute(
        "UPDATE reaction_configurations_v1 SET reaction_descriptor_id = 'safety.posture_check'"
    )
    initial = read_reaction_authority(connection, "reaction-1")
    assert initial.administrative_action_authorized is False
    assert initial.household_consent is None
    result, changed = WriteReactionAuthority(
        _authority("promote", "promote-1", "admin-1"), True, LINKS, WHEN
    )(connection)
    assert changed and result.outcome == "applied"
    state = read_reaction_authority(connection, "reaction-1")
    assert state.administrative_action_authorized is True
    assert state.household_consent is None
    assert connection.execute(
        "SELECT household_consent FROM reaction_authority_transitions_v1"
    ).fetchone() == (None,)


def test_one_authority_removal_revokes_two_distinct_reactions():
    connection = _database()
    connection.execute(
        "INSERT INTO reaction_roots_v1 VALUES (?, ?, ?, ?)",
        ("reaction-2", "generation-2", "admin-1", WHEN),
    )
    connection.execute(
        "INSERT INTO reaction_configurations_v1 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "generation-2",
            "reaction-2",
            0,
            "routine.actuation_bundle",
            "1",
            "fingerprint-2",
            "plan-2",
            "admin-1",
            WHEN,
        ),
    )
    stage, _ = _stage(connection, "stage-1", ("person-1",))
    for reaction_id, generation_id in (
        ("reaction-1", "generation-1"),
        ("reaction-2", "generation-2"),
    ):
        promoted, _ = WriteReactionAuthority(
            ReactionAuthorityRequest(
                "promote",
                "promote-" + reaction_id,
                "corr-1",
                "admin-1",
                reaction_id,
                generation_id,
                None,
            ),
            True,
            LINKS,
            WHEN,
        )(connection)
        granted, _ = WriteReactionAuthority(
            ReactionAuthorityRequest(
                "set_consent",
                "grant-" + reaction_id,
                "corr-1",
                "resident-1",
                reaction_id,
                generation_id,
                promoted.resulting_ref,
                True,
            ),
            False,
            LINKS,
            WHEN,
        )(connection)
        assert granted.outcome == "applied"
    removed, _ = _stage(
        connection,
        "stage-2",
        (),
        stage.resulting_ref,
        (
            ("reaction-1", "resident-1", "revoke_current_consent"),
            ("reaction-2", "resident-1", "revoke_current_consent"),
        ),
    )
    assert removed.outcome == "applied"
    first = read_reaction_authority(connection, "reaction-1")
    second = read_reaction_authority(connection, "reaction-2")
    assert first.household_consent is second.household_consent is False
    assert first.authority_transition_id != second.authority_transition_id
