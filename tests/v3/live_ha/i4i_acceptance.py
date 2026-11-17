"""I4i isolated HA acceptance: Heima occupancy, health and automation-state entities.

Run from the repository root with the V3 virtualenv:
`.venv-v3/bin/python -m tests.v3.live_ha.i4i_acceptance`. The change sets built here
are also staged by `tests/v3/live_ha/test_i4i_lab_change_sets.py`, so a fixture error
fails in pytest before a lab run.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from typing import Any

from custom_components.heima.v3.runtime.change_set_staging import decode_change_set
from custom_components.heima.v3.runtime.object_definition_fingerprint import (
    object_definition_fingerprint,
)
from tests.v3.live_ha import lab_session
from tests.v3.live_ha.i3_prepare_composition import change_set as i3_change_set

ROOM = {"scope": "room", "room_id": "lab_room", "zone_id": None, "room_ids": None}
AUX_ENTITY = "input_boolean.heima_v3_aux_motion"
FIRST_START_OPERATION = "heima-v3-i4i-first-start"


def add_aux_motion(configuration: str) -> str:
    """Add a second motion source for the removable auxiliary Room."""
    configuration = configuration.replace(
        "  heima_v3_motion:\n",
        "  heima_v3_aux_motion:\n    name: Heima V3 aux motion source\n  heima_v3_motion:\n",
        1,
    )
    return configuration.replace(
        "      - name: Heima V3 motion\n",
        "      - name: Heima V3 aux motion\n"
        "        unique_id: heima_v3_aux_motion\n"
        "        device_class: motion\n"
        "        state: \"{{ is_state('input_boolean.heima_v3_aux_motion', 'on') }}\"\n"
        "      - name: Heima V3 motion\n",
        1,
    )


def _layer5(kind: str, object_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    if kind == "guard_profile":
        payload = {
            "guard_profile_id": object_id,
            "subject": payload["subject"],
            "bindings": [
                {
                    "capability": {key: binding[key] for key in ("capability_id", "version")},
                    "canonical_binding": {key: binding[key] for key in ("fact_type", "where")},
                }
                for binding in payload["bindings"]
            ],
        }
    elif kind == "reaction":
        payload = {
            "reaction_id": object_id,
            "reaction_descriptor_id": payload.pop("reaction_descriptor_id"),
            "reaction_descriptor_version": payload.pop("reaction_descriptor_version"),
            "relation_profile": None,
            "subject": payload.pop("subject"),
            "canonical_descriptor_configuration": payload,
            "display_name": payload.pop("display_name", None),
        }
    return {
        "owner_layer": "layer5",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def _routine(reaction_id: str, from_value: str, to_value: str, power: bool) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "display_name": "Lab entry lights"
        if reaction_id == "lab_entry_on"
        else "Lab vacancy lights",
        "reaction_descriptor_id": "routine.actuation_bundle",
        "reaction_descriptor_version": "1",
        "subject": ROOM,
        "trigger": {
            "kind": "state_transition",
            "fact_type": "occupancy",
            "where": ROOM,
            "from_value": from_value,
            "to_value": to_value,
        },
        "canonical_envelope": {
            "axes": [],
            "supported_cells": [{"axis_values": [], "support": None, "calibrated": None}],
        },
        "bundle": [
            {
                "actuator_id": "lab_light",
                "controlled_channel": "on_off",
                "action_intent": "light_state",
                "parameters": {"power": power},
            }
        ],
        "guard_profile_id": "lab_occupancy",
        "timing_path_id": None,
        "maximum_delay_seconds": None,
    }
    if not power:
        payload.update(
            timing_path_id="room_vacancy_return_delay",
            minimum_delay_seconds=60,
            seed_delay_seconds=60,
            maximum_delay_seconds=60,
        )
    return _layer5("reaction", reaction_id, payload)


def first_start_change_set(person_id: str, resident_user_id: str) -> dict[str, Any]:
    """Two occupancy Rooms (one removable), the light, two Reactions and the resident."""
    requested = i3_change_set()
    renames = (
        ("lab_room_physical", "lab_aux_physical"),
        ("lab_motion", "lab_aux_motion"),
        ("lab_room", "lab_aux"),
        ("lab-pir", "lab-aux-pir"),
        ("heima_v3_motion", "heima_v3_aux_motion"),
    )
    for kind, source_id in (
        ("room", "lab_room"),
        ("sensor", "lab_motion"),
        ("fusion_rule", "lab_room_physical"),
    ):
        source = next(
            item
            for item in requested["edits"]
            if item["object_kind"] == kind and item["object_id"] == source_id
        )
        text = json.dumps(copy.deepcopy(source))
        for old, new in renames:
            text = text.replace(old, new)
        added = json.loads(text)
        if kind == "room":
            added["payload"]["display_name"] = "Aux Room"
        requested["edits"].append(added)
    for item in requested["edits"]:
        if item["object_kind"] == "fusion_rule":
            item["payload"]["stability"]["to_false"] = {"seconds": 1}
        if item["object_id"] == "lab_light":
            item["payload"]["hold_duration"] = {"seconds": 75}
    requested["edits"].append(
        _layer5(
            "guard_profile",
            "lab_occupancy",
            {
                "subject": ROOM,
                "bindings": [
                    {
                        "capability_id": "occupancy",
                        "version": "1",
                        "fact_type": "occupancy",
                        "where": {
                            "scope": "casa",
                            "room_id": None,
                            "zone_id": None,
                            "room_ids": None,
                        },
                    }
                ],
            },
        )
    )
    requested["edits"].append(_routine("lab_entry_on", "absent", "present", True))
    requested["edits"].append(_routine("lab_vacancy_off", "present", "absent", False))
    requested["edits"].append(
        {
            "owner_layer": "layer2",
            "object_kind": "person",
            "object_id": person_id,
            "operation": "add",
            "expected_fingerprint": None,
            "payload": {
                "ha_person_id": person_id,
                "household_role": "resident",
                "ha_user_id": resident_user_id,
            },
        }
    )
    requested["edits"].sort(
        key=lambda item: (item["owner_layer"], item["object_kind"], item["object_id"])
    )
    return requested


def successor_change_sets(
    first_start: dict[str, Any], base: str
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Rename the main Room, then remove the auxiliary Room with its Sensor and Fusion.

    The removal's base is replaced by the rename's resulting generation at run time.
    """
    decoded = decode_change_set(first_start)
    objects = {
        (kind, getattr(item, attribute)): item
        for kind, attribute, items in (
            ("room", "room_id", decoded.definitions.rooms),
            ("sensor", "sensor_id", decoded.definitions.sensors),
            ("fusion_rule", "fusion_id", decoded.definitions.fusions),
        )
        for item in items
    }

    def edit(kind: str, object_id: str, operation: str, payload: Any) -> dict[str, Any]:
        return {
            "owner_layer": "layer2",
            "object_kind": kind,
            "object_id": object_id,
            "operation": operation,
            "expected_fingerprint": object_definition_fingerprint(kind, objects[(kind, object_id)]),
            "payload": payload,
        }

    room = next(
        item["payload"]
        for item in first_start["edits"]
        if item["object_kind"] == "room" and item["object_id"] == "lab_room"
    )
    rename = {
        "base_composed_generation_id": base,
        "edits": [edit("room", "lab_room", "replace", {**room, "display_name": "Lounge"})],
    }
    remove = {
        "base_composed_generation_id": base,
        "edits": [
            edit(kind, object_id, "remove", None)
            for kind, object_id in (
                ("fusion_rule", "lab_aux_physical"),
                ("room", "lab_aux"),
                ("sensor", "lab_aux_motion"),
            )
        ],
    }
    return rename, remove


PRECHECK = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    health = await admin.wait(lambda: admin.entity("heima_v3_health"), "health entity")
    await admin.wait(lambda: admin.is_state("heima_v3_health", "error"), "health error without manifest")
    assert not any(x["unique_id"].startswith("heima_v3_occupancy_") for x in await admin.registry())
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=args["change_set"])
    assert not preview["errors"], [x.get("code") for x in preview["errors"]]
    applied = await admin.cmd("heima/v3/change_set/apply", change_set=args["change_set"],
                              impact_fingerprint=preview["impact_fingerprint"],
                              operation_id=args["operation_id"])
    # The diagnostic automation-state entity is disabled by default. Heima's entities are a
    # YAML platform without a config entry, so HA activates an enabled entity only after a
    # restart; enable it here, before the activation restart the caller performs.
    reaction = "heima_v3_automation_lab_entry_on"
    entity = await admin.wait(lambda: admin.entity(reaction), "Reaction entity")
    if entity.get("disabled_by") is not None:
        await admin.cmd("config/entity_registry/update", entity_id=entity["entity_id"], disabled_by=None)
    return {"health_without_manifest": "error", "generation_id": applied["composed_generation_id"]}
"""

ACCEPTANCE = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    room, house = "heima_v3_occupancy_room_lab_room", "heima_v3_occupancy_casa"
    aux, reaction = "heima_v3_occupancy_room_lab_aux", "heima_v3_automation_lab_entry_on"
    await admin.wait(lambda: admin.is_state("heima_v3_health", "ok"), "health ok")
    try:
        await admin.wait(lambda: admin.is_state(reaction, "trial"), "Reaction trial")
    except AssertionError:
        row = await admin.entity(reaction)
        seen = await admin.state(reaction)
        detail = {
            "registry": None if row is None else {k: row.get(k) for k in ("entity_id", "disabled_by", "platform")},
            "state": None if seen is None else seen["state"],
        }
        raise AssertionError("Reaction trial not reached: " + json.dumps(detail))
    for source, unique_id in (("input_boolean.heima_v3_aux_motion", aux),
                              ("input_boolean.heima_v3_motion", room),
                              ("input_boolean.heima_v3_casa_motion", house)):
        await admin.set_input(source, False)
        await asyncio.sleep(0.4)
        await admin.set_input(source, True)
        await admin.wait(lambda: admin.is_state(unique_id, "on"), unique_id + " present")
    for source, unique_id in (("input_boolean.heima_v3_aux_motion", aux),
                              ("input_boolean.heima_v3_motion", room),
                              ("input_boolean.heima_v3_casa_motion", house)):
        await admin.set_input(source, False)
        await admin.wait(lambda: admin.is_state(unique_id, "off"), unique_id + " absent")
    staged = await admin.cmd("heima/v3/consent_authority/stage", operation_id="i4i-stage",
                             correlation_id="i4i", expected_authority_generation_id=None,
                             person_ids=[args["person_id"]], dispositions=[])
    assert staged["outcome"] == "applied", staged["outcome"]
    promoted = await admin.cmd("heima/v3/reactions/promote", operation_id="i4i-promote",
                               correlation_id="i4i", reaction_id="lab_entry_on",
                               expected_configuration_generation_id=args["reaction_generation"],
                               expected_authority_transition_id=None)
    assert promoted["outcome"] == "applied", promoted["outcome"]
    await admin.wait(lambda: admin.is_state(reaction, "awaiting_consent"), "awaiting consent")
    resident = await connect(args["resident"])
    consent = await resident.cmd("heima/v3/reactions/set_consent", operation_id="i4i-consent",
                                 correlation_id="i4i", reaction_id="lab_entry_on",
                                 expected_configuration_generation_id=args["reaction_generation"],
                                 expected_authority_transition_id=promoted["resulting_ref"],
                                 household_consent=True)
    assert consent["outcome"] == "applied", consent["outcome"]
    await admin.wait(lambda: admin.is_state(reaction, "automatic"), "Reaction automatic")
    original = await admin.entity(room)
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=args["rename"])
    assert not preview["errors"], [x.get("code") for x in preview["errors"]]
    renamed = await admin.cmd("heima/v3/change_set/apply", change_set=args["rename"],
                              impact_fingerprint=preview["impact_fingerprint"], operation_id="i4i-rename")
    async def has_new_name():
        row = await admin.state(room)
        return row if row and "Lounge" in row.get("attributes", {}).get("friendly_name", "") else None
    await admin.wait(has_new_name, "renamed room entity")
    updated = await admin.entity(room)
    assert (updated["unique_id"], updated["entity_id"]) == (original["unique_id"], original["entity_id"])
    remove = dict(args["remove"], base_composed_generation_id=renamed["composed_generation_id"])
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=remove)
    assert not preview["errors"], [x.get("code") for x in preview["errors"]]
    await admin.cmd("heima/v3/change_set/apply", change_set=remove,
                    impact_fingerprint=preview["impact_fingerprint"], operation_id="i4i-remove")
    async def aux_removed():
        return not any(x["unique_id"] == aux for x in await admin.registry())
    await admin.wait(aux_removed, "aux occupancy entity removed")
    # Replacing the active cycle after a configuration change may report a transient
    # degradation until a fresh complete intake; health must settle back to ok.
    try:
        await admin.wait(lambda: admin.is_state("heima_v3_health", "ok"), "health ok after edits")
    except AssertionError:
        seen = await admin.state("heima_v3_health")
        raise AssertionError("health after edits: " + json.dumps(seen and seen["state"]))
    return {"entry_exit_room_house": True, "automation_trial_awaiting_automatic": True,
            "rename_keeps_unique_id": True, "removed_entity": True}
"""

AFTER_RESTART = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    room = "heima_v3_occupancy_room_lab_room"
    # The API answers before Heima's platforms load; wait for the entity itself.
    first = await admin.wait(lambda: admin.state(room), "room entity after restart", timeout=60)
    seen = first["state"]
    assert seen in ("unavailable", "off", "on"), seen
    await admin.wait(lambda: admin.is_state("heima_v3_health", "ok"), "health ok after restart")
    ids = {x["unique_id"] for x in await admin.registry()}
    assert "heima_v3_occupancy_room_lab_aux" not in ids
    await admin.wait(lambda: admin.is_state("heima_v3_automation_lab_entry_on", "automatic"),
                     "automation state durable")
    async def committed():
        row = await admin.state(room)
        return row if row and row["state"] in ("on", "off") else None
    await admin.wait(committed, "first committed room value after restart", timeout=60)
    return {"first_room_state_after_restart": seen, "removed_stays_removed": True,
            "health_ok": True, "automation_durable": True}
"""


def _reaction_generation() -> str:
    with sqlite3.connect(f"file:{lab_session.DATABASE}?mode=ro", uri=True) as db:
        row = db.execute(
            "select configuration_generation_id from reaction_configurations_v1 "
            "where reaction_id = 'lab_entry_on'"
        ).fetchone()
    if row is None:
        raise RuntimeError("Lab Reaction configuration was not committed")
    return str(row[0])


def main() -> None:
    with lab_session.lab_session(configure=add_aux_motion, prefix="heima-i4i") as lab:
        request = first_start_change_set(lab.person_id, lab.resident.user_id)
        staged = lab.in_container(
            "first start and health precheck",
            PRECHECK,
            {
                "admin": lab.admin.access_token,
                "change_set": request,
                "operation_id": FIRST_START_OPERATION,
            },
        )
        print(
            json.dumps({"health_without_manifest": staged["health_without_manifest"]}),
            flush=True,
        )
        lab.run("activate staged Reactions", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        rename, remove = successor_change_sets(request, staged["generation_id"])
        result = lab.in_container(
            "I4i acceptance",
            ACCEPTANCE,
            {
                **lab.tokens(),
                "person_id": lab.person_id,
                "reaction_generation": _reaction_generation(),
                "rename": rename,
                "remove": remove,
            },
        )
        print(json.dumps(result), flush=True)
        lab.run("restart for entity availability", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        print(
            json.dumps(lab.in_container("after restart", AFTER_RESTART, lab.tokens())),
            flush=True,
        )


if __name__ == "__main__":
    main()
