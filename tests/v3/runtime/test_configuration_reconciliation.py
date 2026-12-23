"""Count-only reconciliation occurrence and its notification fact."""

from hashlib import sha256
from types import SimpleNamespace

import pytest

from custom_components.heima.v3.adapters.ha.system_health_notifications import (
    load_notification_templates,
    render_configuration_reconciliation,
)
from custom_components.heima.v3.contracts.configuration_reconciliation import (
    ConfigurationReconciliationOccurrence,
    ReconciliationChangeCount,
)
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.runtime.configuration_reconciliation import (
    build_configuration_reconciliation_occurrence,
)
from custom_components.heima.v3.runtime.ha_inventory_snapshot import ReconciliationHold
from custom_components.heima.v3.runtime.room_staging import Room
from custom_components.heima.v3.runtime.system_health_notification import (
    CONFIGURATION_RECONCILED,
    reconciliation_phase,
)

NOW = EvidenceInstant("2026-12-23T12:00:00.000000+00:00")


def manifest(generation="composed-test"):
    return SimpleNamespace(composed_generation_id=generation, effective_at=NOW)


def room(room_id):
    return Room(room_id, room_id, None, None)


def occurrence(changes, generation="composed-test"):
    return ConfigurationReconciliationOccurrence(
        sha256(("configuration.reconciled.operation.v1:" + generation).encode()).hexdigest(),
        generation,
        changes,
        NOW,
    )


@pytest.mark.spec("CA4-254/S21")
def test_first_system_commit_counts_each_room_under_own_id():
    result = build_configuration_reconciliation_occurrence(
        {}, {"cucina": room("cucina"), "sala": room("sala")}, (), (), manifest()
    )
    assert result.changes == (
        ReconciliationChangeCount("room", "added", "cucina", 1),
        ReconciliationChangeCount("room", "added", "sala", 1),
    )
    fact = CONFIGURATION_RECONCILED.core_adapter(result, None)
    title, message = render_configuration_reconciliation(
        fact, "en", load_notification_templates(), {"cucina": "Kitchen", "sala": "Lounge"}
    )
    assert title == "Configuration reconciled"
    assert message == "Heima updated the configuration: Kitchen added; Lounge added"


@pytest.mark.parametrize(
    ("locale", "kind", "change", "room_id", "count", "expected"),
    [
        ("en", "actuator", "added", "cucina", 2, "2 lights added in Kitchen"),
        ("it", "actuator", "added", "cucina", 2, "2 luci aggiunte in Cucina"),
        ("en", "room", "added", "cucina", 1, "Kitchen added"),
        ("it", "room", "added", "cucina", 1, "Cucina aggiunta"),
        ("en", "room", "held", "sala", 1, "Lounge placed on hold"),
        ("it", "room", "held", "sala", 1, "Sala sospesa"),
        ("en", "room", "released", "living", 1, "Living released from hold"),
        ("it", "room", "released", "living", 1, "Living sbloccata"),
        ("en", "sensor", "removed", None, 1, "1 sensor removed at home"),
        ("it", "sensor", "removed", None, 1, "1 sensore rimosso in casa"),
        ("en", "unknown_kind", "added", "cucina", 1, "1 change added for unknown_kind in Kitchen"),
        (
            "it",
            "unknown_kind",
            "added",
            "cucina",
            1,
            "1 modifica aggiunta per unknown_kind in Cucina",
        ),
    ],
)
def test_reconciliation_message_is_a_complete_phrase(
    locale, kind, change, room_id, count, expected
):
    fact = CONFIGURATION_RECONCILED.core_adapter(
        occurrence((ReconciliationChangeCount(kind, change, room_id, count),)), None
    )
    title, message = render_configuration_reconciliation(
        fact,
        locale,
        load_notification_templates(),
        {
            "cucina": "Kitchen" if locale == "en" else "Cucina",
            "sala": "Lounge" if locale == "en" else "Sala",
            "living": "Living",
        },
    )
    assert title == (
        "Configuration reconciled" if locale == "en" else "Configurazione riconciliata"
    )
    assert (
        message
        == (
            "Heima updated the configuration: "
            if locale == "en"
            else "Heima ha aggiornato la configurazione: "
        )
        + expected
    )


@pytest.mark.parametrize("locale", ["en", "it"])
def test_all_reconciliation_templates_fit_byte_bounds(locale):
    resources = load_notification_templates()[locale]
    prefix = "notification.configuration.reconciled.v1."
    assert len(resources[prefix + "title"].encode("utf-8")) <= 120
    for key, phrase in resources.items():
        if not key.startswith(prefix):
            continue
        for count in (1, 2):
            rendered = phrase.format(count=count, room="A" * 80, kind="unknown_kind")
            assert len((resources[prefix + "message"] + rendered).encode("utf-8")) <= 600


@pytest.mark.spec("CA4-254/S22")
def test_released_hold_only_is_audit_phase():
    held = ReconciliationHold("room", "living", {"room_id": "living"}, "staging_error", ())
    result = build_configuration_reconciliation_occurrence(
        {"living": room("living")},
        {"living": room("living")},
        (held,),
        (),
        manifest(),
    )
    assert result.changes == (ReconciliationChangeCount("room", "released", "living", 1),)
    assert reconciliation_phase(result) == "holds_released"
    assert (
        CONFIGURATION_RECONCILED.core_adapter(result, None).value.context["phase"]
        == "holds_released"
    )


@pytest.mark.spec("CA4-254/S23")
def test_new_room_and_released_hold_count_but_older_hold_does_not():
    released = ReconciliationHold("room", "living", {}, "staging_error", ())
    older = ReconciliationHold("room", "study", None, "staging_error", ())
    result = build_configuration_reconciliation_occurrence(
        {"living": room("living")},
        {"living": room("living"), "cucina": room("cucina")},
        (released, older),
        (older,),
        manifest(),
    )
    assert result.changes == (
        ReconciliationChangeCount("room", "added", "cucina", 1),
        ReconciliationChangeCount("room", "released", "living", 1),
    )
    assert reconciliation_phase(result) == "committed"


def test_held_addition_and_removal_do_not_count_as_room_changes():
    addition = ReconciliationHold("room", "new", None, "staging_error", ())
    removal = ReconciliationHold("room", "old", {"room_id": "old"}, "staging_error", ())
    result = build_configuration_reconciliation_occurrence(
        {"old": room("old")},
        {"old": room("old")},
        (),
        (addition, removal),
        manifest(),
    )
    assert result.changes == (
        ReconciliationChangeCount("room", "held", "new", 1),
        ReconciliationChangeCount("room", "held", "old", 1),
    )


@pytest.mark.parametrize(
    "changes", [(), (ReconciliationChangeCount("room", "added", "cucina", 1),) * 2]
)
def test_empty_or_repeated_changes_rejected(changes):
    with pytest.raises(ValueError):
        occurrence(changes)


def test_zero_count_rejected():
    with pytest.raises(ValueError):
        ReconciliationChangeCount("room", "added", "cucina", 0)


@pytest.mark.parametrize(
    ("first_room", "valid"),
    [(None, True), ("z", False)],
)
def test_canonical_room_sort_uses_empty_key_for_house(first_room, valid):
    changes = (
        ReconciliationChangeCount("sensor", "added", first_room, 1),
        ReconciliationChangeCount("sensor", "added", "a", 1),
    )
    if valid:
        assert occurrence(changes).changes == changes
    else:
        with pytest.raises(ValueError, match="canonical unique order"):
            occurrence(changes)


@pytest.mark.spec("CA4-254/S24")
@pytest.mark.parametrize("locale", ["en", "it"])
def test_forty_rooms_message_fits_bound_and_counts_omitted(locale):
    changes = tuple(
        ReconciliationChangeCount("room", "added", f"room_{i:02d}", 1) for i in range(40)
    )
    fact = CONFIGURATION_RECONCILED.core_adapter(occurrence(changes), None)
    names = {
        change.room_id: f"Very long Room name number {i:02d}" for i, change in enumerate(changes)
    }
    _, message = render_configuration_reconciliation(
        fact, locale, load_notification_templates(), names
    )
    assert len(message.encode("utf-8")) <= 600
    visible = sum(name in message for name in names.values())
    assert visible < 40
    assert (
        load_notification_templates()[locale][
            "notification.configuration.reconciled.v1.more.other"
        ].format(count=40 - visible)
        in message
    )
