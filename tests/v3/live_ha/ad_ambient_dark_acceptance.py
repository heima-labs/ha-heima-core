"""AD (CA4-192) isolated HA acceptance: the optional `ambient_dark` routine guard.

Run from the repository root with the V3 virtualenv:
`.venv-v3/bin/python -m tests.v3.live_ha.ad_ambient_dark_acceptance`.
The lab session uses a fresh V3 database, restores the lab config byte for byte and
revokes its temporary credentials. It acts only on the isolated lab's template entities.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from tests.v3.live_ha import lab_session
from tests.v3.live_ha.i3_prepare_composition import change_set as i3_change_set
from tests.v3.live_ha.i4i_acceptance import _layer5, _reaction_generation, _routine

ROOM = {"scope": "room", "room_id": "lab_room", "zone_id": None, "room_ids": None}
OPERATION = "heima-v3-ad-first-start"


def add_lux_source(configuration: str) -> str:
    """Add a lux template Sensor driven by an input_number, with an availability break."""
    configuration = configuration.replace(
        "input_boolean:\n",
        "input_number:\n"
        "  heima_v3_lux:\n"
        "    name: Heima V3 lux source\n"
        "    min: 0\n"
        "    max: 2000\n"
        "    step: 1\n"
        "    initial: 300\n"
        "\n"
        "input_boolean:\n"
        "  heima_v3_lux_break:\n"
        "    name: Heima V3 lux availability break\n",
        1,
    )
    return configuration.replace(
        "template:\n",
        "template:\n"
        "  - sensor:\n"
        "      - name: Heima V3 lux\n"
        "        unique_id: heima_v3_lux\n"
        "        unit_of_measurement: lx\n"
        "        device_class: illuminance\n"
        "        state_class: measurement\n"
        "        availability: \"{{ is_state('input_boolean.heima_v3_lux_break', 'off') }}\"\n"
        "        state: \"{{ states('input_number.heima_v3_lux') | int }}\"\n",
        1,
    )


def first_start_change_set(person_id: str, resident_user_id: str) -> dict[str, Any]:
    """The I3 Room, casa, motion and light, a lux Sensor, its dark condition and one routine."""
    requested = i3_change_set()
    for item in requested["edits"]:
        if item["object_kind"] == "fusion_rule":
            item["payload"]["stability"]["to_false"] = {"seconds": 1}
        if item["object_id"] == "lab_light":
            item["payload"]["hold_duration"] = {"seconds": 75}
    layer2 = [
        (
            "sensor",
            "lab_lux",
            {
                "sensor_id": "lab_lux",
                "binding": {
                    "kind": "state_read_binding",
                    "entity_id": "sensor.heima_v3_lux",
                    "source": "state",
                },
                "where": {**ROOM, "zone_id": None, "room_ids": None},
                "fact_type": "room_signal.illuminance",
                "interpretation": {"kind": "numeric_interpretation"},
                "device_id": None,
                "related_opening_id": None,
                "unit": "lx",
                "unit_contract": {
                    "source_unit": "lx",
                    "canonical_unit": "lx",
                    "source_unit_authority": "ha_state_metadata",
                    "conversion_ref": None,
                },
                "max_source_age": None,
                "numeric_bounds": None,
                "expected_device_class": "illuminance",
                "expected_state_class": "measurement",
                "reliability": 1.0,
                "physical_evidence_admission": None,
                "physical_evidence_vacancy": None,
                "recovery_observation": "none",
                "correlation_group": None,
                "display_name": None,
            },
        ),
        (
            "fusion_rule",
            "lab_dark",
            {
                "fusion_id": "lab_dark",
                "inputs": [
                    {
                        "fact_type": "room_signal.illuminance",
                        "where": {**ROOM, "zone_id": None, "room_ids": None},
                        "previous_cycle": False,
                    },
                    {
                        "fact_type": "room_signal.dark",
                        "where": {**ROOM, "zone_id": None, "room_ids": None},
                        "previous_cycle": True,
                    },
                ],
                "strategy": {
                    "kind": "formula_strategy",
                    "formula_id": "numeric.hysteresis_condition.v1",
                    "configuration": {
                        "source_unit": "lx",
                        "direction": "below",
                        "entry_threshold": 20,
                        "exit_threshold": 40,
                    },
                },
                "produces": "room_signal.dark",
                "where": {**ROOM, "zone_id": None, "room_ids": None},
                "stability": None,
            },
        ),
        (
            "person",
            person_id,
            {
                "ha_person_id": person_id,
                "household_role": "resident",
                "ha_user_id": resident_user_id,
            },
        ),
    ]
    for kind, object_id, payload in layer2:
        requested["edits"].append(
            {
                "owner_layer": "layer2",
                "object_kind": kind,
                "object_id": object_id,
                "operation": "add",
                "expected_fingerprint": None,
                "payload": payload,
            }
        )
    requested["edits"].append(
        _layer5(
            "guard_profile",
            "lab_occupancy",
            {
                "subject": ROOM,
                "bindings": [
                    {
                        "capability_id": "ambient_dark",
                        "version": "1",
                        "fact_type": "room_signal.dark",
                        "where": ROOM,
                    },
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
                    },
                ],
            },
        )
    )
    requested["edits"].append(_routine("lab_entry_on", "absent", "present", True))
    requested["edits"].sort(
        key=lambda item: (item["owner_layer"], item["object_kind"], item["object_id"])
    )
    return requested


APPLY = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=args["change_set"])
    assert not preview["errors"], [(x.get("code"), x.get("field_path")) for x in preview["errors"]]
    applied = await admin.cmd("heima/v3/change_set/apply", change_set=args["change_set"],
                              impact_fingerprint=preview["impact_fingerprint"],
                              operation_id=args["operation_id"])
    profile = (await admin.cmd("heima/v3/objects/get", object_kind="guard_profile",
                               object_id="lab_occupancy"))["object"]["definition"]
    reaction_definition = (await admin.cmd("heima/v3/objects/get", object_kind="reaction",
                                         object_id="lab_entry_on"))["object"]["definition"]
    assert set(profile) == {"guard_profile_id", "subject", "bindings"}
    assert set(profile["bindings"][0]) == {"capability", "canonical_binding"}
    assert set(reaction_definition) == {"reaction_id", "reaction_descriptor_id",
        "reaction_descriptor_version", "relation_profile", "subject",
        "canonical_descriptor_configuration", "display_name", "group_label"}
    assert reaction_definition["relation_profile"] is None
    assert "trigger" in reaction_definition["canonical_descriptor_configuration"]
    reaction = "heima_v3_automation_lab_entry_on"
    entity = await admin.wait(lambda: admin.entity(reaction), "Reaction entity")
    if entity.get("disabled_by") is not None:
        await admin.cmd("config/entity_registry/update", entity_id=entity["entity_id"], disabled_by=None)
    return {"applied": True, "generation_id": applied["composed_generation_id"]}
"""

SEQUENCE = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    room, house = "heima_v3_occupancy_room_lab_room", "heima_v3_occupancy_casa"
    reaction = "heima_v3_automation_lab_entry_on"
    await admin.wait(lambda: admin.is_state("heima_v3_health", "ok"), "health ok")
    await admin.wait(lambda: admin.is_state(reaction, "trial"), "Reaction trial")
    staged = await admin.cmd("heima/v3/consent_authority/stage", operation_id="ad-stage",
                             correlation_id="ad", expected_authority_generation_id=None,
                             person_ids=[args["person_id"]], dispositions=[])
    assert staged["outcome"] == "applied", staged["outcome"]
    promoted = await admin.cmd("heima/v3/reactions/promote", operation_id="ad-promote",
                               correlation_id="ad", reaction_id="lab_entry_on",
                               expected_configuration_generation_id=args["reaction_generation"],
                               expected_authority_transition_id=None)
    assert promoted["outcome"] == "applied", promoted["outcome"]
    resident = await connect(args["resident"])
    consent = await resident.cmd("heima/v3/reactions/set_consent", operation_id="ad-consent",
                                 correlation_id="ad", reaction_id="lab_entry_on",
                                 expected_configuration_generation_id=args["reaction_generation"],
                                 expected_authority_transition_id=promoted["resulting_ref"],
                                 household_consent=True)
    assert consent["outcome"] == "applied", consent["outcome"]
    await admin.wait(lambda: admin.is_state(reaction, "automatic"), "Reaction automatic")

    async def lux(value):
        await admin.cmd("call_service", domain="input_number", service="set_value",
                        service_data={"entity_id": "input_number.heima_v3_lux", "value": value})

    async def light_on():
        states = await admin.cmd("get_states")
        row = next(x for x in states if x["entity_id"] == "input_boolean.heima_v3_light")
        return row["state"] == "on"

    async def enter():
        await admin.set_input("input_boolean.heima_v3_motion", True)
        await admin.wait(lambda: admin.is_state(room, "on"), "room present")

    async def leave():
        await admin.set_input("input_boolean.heima_v3_motion", False)
        await admin.wait(lambda: admin.is_state(room, "off"), "room absent")

    result = {}
    await admin.set_input("input_boolean.heima_v3_casa_motion", True)
    await admin.wait(lambda: admin.is_state(house, "on"), "casa present")
    await admin.set_input("input_boolean.heima_v3_light", False)
    await asyncio.sleep(1)

    # S2: daylight entry (300 lx) is blocked.
    await lux(300)
    await asyncio.sleep(1)
    await enter()
    await asyncio.sleep(3)
    result["s2_daylight_light_on"] = await light_on()
    await leave()

    # S3: lux Sensor unavailable -> dark output unavailable -> blocked.
    await admin.set_input("input_boolean.heima_v3_lux_break", True)
    await asyncio.sleep(1)
    await enter()
    await asyncio.sleep(3)
    result["s3_unavailable_light_on"] = await light_on()
    await leave()
    await admin.set_input("input_boolean.heima_v3_lux_break", False)

    # S1: dark entry (5 lx) is admitted and switches the light on.
    await lux(5)
    await asyncio.sleep(1)
    await enter()
    await admin.wait(light_on, "S1 light on")
    result["s1_dark_light_on"] = True

    # S4: the light raises lux above the exit threshold; the admitted action is not revoked.
    await lux(400)
    await asyncio.sleep(4)
    result["s4_light_still_on"] = await light_on()
    return result
"""


def _decisions() -> list[dict[str, Any]]:
    with sqlite3.connect(f"file:{lab_session.DATABASE}?mode=ro", uri=True) as db:
        rows = db.execute("select fact_bytes from cycle_facts_v1").fetchall()
    values = []
    for (blob,) in rows:
        fact = json.loads(blob)["fact"]
        if fact["fact_type"].startswith("reaction.decision."):
            value = fact["value"]
            values.append(
                {
                    key: value[key]
                    for key in (
                        "outcome",
                        "admission",
                        "admission_suppression_codes",
                        "failed_guard_capabilities",
                    )
                }
            )
    return values


def main() -> None:
    with lab_session.lab_session(configure=add_lux_source, prefix="heima-ad") as lab:
        request = first_start_change_set(lab.person_id, lab.resident.user_id)
        staged = lab.in_container(
            "first start with ambient_dark",
            APPLY,
            {
                "admin": lab.admin.access_token,
                "change_set": request,
                "operation_id": OPERATION,
            },
        )
        print(json.dumps({"applied": staged["applied"]}), flush=True)
        lab.run("activate staged Reaction", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        result = lab.in_container(
            "AD sequence",
            SEQUENCE,
            {
                **lab.tokens(),
                "person_id": lab.person_id,
                "reaction_generation": _reaction_generation(),
            },
        )
        print(json.dumps(result), flush=True)
        blocked = [
            item
            for item in _decisions()
            if item["admission"] == "blocked"
            and "action_guard_active" in item["admission_suppression_codes"]
        ]
        print(
            json.dumps(
                {
                    "blocked_by_ambient_dark": len(blocked),
                    "failed_guard_capabilities": sorted(
                        {cap for item in blocked for cap in item["failed_guard_capabilities"]}
                    ),
                    "admitted": sum(1 for item in _decisions() if item["admission"] == "admitted"),
                }
            ),
            flush=True,
        )
        assert result == {
            "s2_daylight_light_on": False,
            "s3_unavailable_light_on": False,
            "s1_dark_light_on": True,
            "s4_light_still_on": True,
        }, result
        assert len(blocked) >= 2, blocked


if __name__ == "__main__":
    main()
