"""I1 websocket acceptance in the isolated HA V3 lab; tokens enter only via env."""

import asyncio
import hashlib
import json
import os

import aiohttp

PHASE = os.environ.get("HEIMA_V3_LAB_PHASE")
URL = os.environ.get("HEIMA_V3_LAB_WS_URL", "ws://127.0.0.1:8123/api/websocket")
ADMIN_TOKEN = os.environ.get("HEIMA_V3_LAB_ADMIN_TOKEN")
USER_TOKEN = os.environ.get("HEIMA_V3_LAB_USER_TOKEN")
OPERATION_ID = "heima-v3-i1-lab-first-start"
GENERATION_ID = (
    "composed-"
    + hashlib.sha256(json.dumps(OPERATION_ID, separators=(",", ":")).encode()).hexdigest()
)


def require(condition, label):
    if not condition:
        raise RuntimeError(f"I1 lab assertion failed: {label}")


class HAClient:
    def __init__(self, socket):
        self.socket = socket
        self.next_id = 1

    async def command(self, kind, **fields):
        message_id = self.next_id
        self.next_id += 1
        await self.socket.send_json({"id": message_id, "type": kind, **fields})
        response = await asyncio.wait_for(self.socket.receive_json(), timeout=15)
        require(response.get("id") == message_id and response.get("type") == "result", kind)
        return response


async def connect(session, token):
    socket = await session.ws_connect(URL)
    require((await socket.receive_json()).get("type") == "auth_required", "auth challenge")
    await socket.send_json({"type": "auth", "access_token": token})
    require((await socket.receive_json()).get("type") == "auth_ok", "token authentication")
    return HAClient(socket)


def edit(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


CHANGE_SET = {
    "base_composed_generation_id": None,
    "edits": [
        edit(
            "actuator",
            "lab_light",
            {
                "actuator_id": "lab_light",
                "entity_id": "light.heima_v3_light",
                "where": {
                    "scope": "room",
                    "room_id": "lab_room",
                    "zone_id": None,
                    "room_ids": None,
                },
                "opening_id": None,
                "is_external": None,
                "display_name": None,
                "actuator_role": None,
                "channels": [
                    {
                        "controlled_channel": "on_off",
                        "channel_kind": "light",
                        "observable_state_contract_id": "light_state_v1",
                        "actuation_adapter_id": "ha_light_v1",
                        "hold_scope": "channel",
                    }
                ],
                "device_id": None,
                "hold_duration": None,
                "power_recovery_policy": "never",
            },
        ),
        edit(
            "opening",
            "lab_window",
            {
                "opening_id": "lab_window",
                "room_id": "lab_room",
                "type": "window",
                "orientation": "east",
                "other_side": "outside",
                "display_name": None,
            },
        ),
        edit(
            "room",
            "lab_room",
            {
                "room_id": "lab_room",
                "ha_area_id": None,
                "display_name": "Lab Room",
                "floor": 0,
                "enclosure": "interior",
            },
        ),
        edit(
            "sensor",
            "lab_motion",
            {
                "sensor_id": "lab_motion",
                "binding": {
                    "kind": "state_read_binding",
                    "entity_id": "binary_sensor.heima_v3_motion",
                    "source": "state",
                },
                "where": {
                    "scope": "room",
                    "room_id": "lab_room",
                    "zone_id": None,
                    "room_ids": None,
                },
                "fact_type": "occupancy.evidence.motion.lab_motion",
                "interpretation": {
                    "kind": "mapping_interpretation",
                    "mapping": {"on": True, "off": False},
                    "default": False,
                },
                "device_id": None,
                "related_opening_id": None,
                "unit": None,
                "unit_contract": None,
                "max_source_age": None,
                "numeric_bounds": None,
                "expected_device_class": None,
                "expected_state_class": None,
                "reliability": 1.0,
                "physical_evidence_admission": "immediate",
                "physical_evidence_vacancy": "required",
                "correlation_group": "lab-pir",
                "recovery_observation": "observed",
                "display_name": None,
            },
        ),
    ],
}


async def before_restart(admin, user):
    admin_session = await admin.command("heima/v3/session")
    require(
        admin_session["success"] and "administrator" in admin_session["result"]["roles"],
        "admin role",
    )
    user_session = await user.command("heima/v3/session")
    require(
        user_session["success"] and "administrator" not in user_session["result"]["roles"],
        "non-admin role",
    )
    denied_apply = await user.command(
        "heima/v3/change_set/apply",
        change_set={"base_composed_generation_id": None, "edits": []},
        impact_fingerprint="invalid",
        operation_id="denied-user-operation",
    )
    require(
        not denied_apply["success"] and denied_apply["error"]["code"] == "unauthorized",
        "non-admin apply denied before Layer 0",
    )
    denied_list = await user.command("heima/v3/objects/list", object_kind="room")
    require(
        not denied_list["success"] and denied_list["error"]["code"] == "unauthorized",
        "non-admin objects/list denied before Layer 0",
    )
    initial = await admin.command("heima/v3/objects/list", object_kind="room")
    require(
        initial["success"]
        and initial["result"]["composed_generation_id"] is None
        and initial["result"]["objects"] == [],
        "first-start objects/list",
    )
    missing = await admin.command("heima/v3/objects/get", object_kind="room", object_id="lab_room")
    require(
        missing["success"]
        and missing["result"]["composed_generation_id"] is None
        and missing["result"]["object"] is None,
        "first-start objects/get",
    )
    for candidate in CHANGE_SET["edits"]:
        checked = await admin.command(
            "heima/v3/change_set/validate_edit", edit=candidate, change_set=CHANGE_SET
        )
        require(
            checked["success"] and checked["result"]["errors"] == [],
            f"validate {candidate['object_kind']}",
        )
    preview = await admin.command("heima/v3/change_set/preview", change_set=CHANGE_SET)
    require(preview["success"] and preview["result"]["errors"] == [], "preview")
    result = preview["result"]
    require(result["base_composed_generation_id"] is None, "preview null base")
    require(len(result["impact"]["candidate_layers"]) == 5, "five staged layers")
    require(len(result["changes"]) == 4, "four field diffs")
    reviewed = result["impact_fingerprint"]
    wrong_fingerprint = await admin.command(
        "heima/v3/change_set/apply",
        change_set=CHANGE_SET,
        impact_fingerprint="wrong",
        operation_id="wrong-fingerprint",
    )
    require(
        not wrong_fingerprint["success"] and wrong_fingerprint["error"]["code"] == "conflict",
        "wrong fingerprint rejected",
    )
    stale = {**CHANGE_SET, "base_composed_generation_id": "stale-generation"}
    wrong_base = await admin.command(
        "heima/v3/change_set/apply",
        change_set=stale,
        impact_fingerprint=reviewed,
        operation_id="wrong-base",
    )
    require(
        not wrong_base["success"] and wrong_base["error"]["code"] == "conflict",
        "stale base rejected",
    )
    unchanged = await admin.command("heima/v3/objects/list", object_kind="room")
    require(
        unchanged["success"] and unchanged["result"]["composed_generation_id"] is None,
        "rejected applies made no mutation",
    )
    applied = await admin.command(
        "heima/v3/change_set/apply",
        change_set=CHANGE_SET,
        impact_fingerprint=reviewed,
        operation_id=OPERATION_ID,
    )
    require(
        applied["success"] and applied["result"]["composed_generation_id"] == GENERATION_ID,
        "atomic apply",
    )
    retry = await admin.command(
        "heima/v3/change_set/apply",
        change_set=CHANGE_SET,
        impact_fingerprint=reviewed,
        operation_id=OPERATION_ID,
    )
    require(
        retry["success"] and retry["result"]["composed_generation_id"] == GENERATION_ID,
        "exact retry",
    )
    old_base = await admin.command(
        "heima/v3/change_set/apply",
        change_set=CHANGE_SET,
        impact_fingerprint=reviewed,
        operation_id="old-null-base-after-install",
    )
    require(
        not old_base["success"] and old_base["error"]["code"] == "conflict",
        "old null base rejected after install",
    )
    for kind, object_id in (
        ("room", "lab_room"),
        ("sensor", "lab_motion"),
        ("actuator", "lab_light"),
    ):
        obj = await admin.command("heima/v3/objects/get", object_kind=kind, object_id=object_id)
        require(
            obj["success"]
            and obj["result"]["composed_generation_id"] == GENERATION_ID
            and obj["result"]["object"]["object_id"] == object_id,
            f"active {kind}",
        )
    print(
        "I1 before_restart PASS: admin apply, non-admin gate, preview, base/fingerprint rejection, retry, active objects"
    )


async def after_restart(admin):
    for kind, object_id in (
        ("room", "lab_room"),
        ("sensor", "lab_motion"),
        ("actuator", "lab_light"),
    ):
        obj = await admin.command("heima/v3/objects/get", object_kind=kind, object_id=object_id)
        require(
            obj["success"]
            and obj["result"]["composed_generation_id"] == GENERATION_ID
            and obj["result"]["object"]["object_id"] == object_id,
            f"restart {kind}",
        )
    print("I1 after_restart PASS: same composed generation and Room, motion Sensor, light Actuator")


async def revoke(client, label):
    listed = await client.command("auth/refresh_tokens")
    require(listed["success"], f"{label} token listing")
    tokens = listed["result"]
    require(
        any(token["client_name"] == f"Heima V3 I1 {label}" for token in tokens),
        f"{label} long-lived token exists",
    )
    for token in tokens:
        if token["is_current"]:
            continue
        deleted = await client.command("auth/delete_refresh_token", refresh_token_id=token["id"])
        require(deleted["success"], f"{label} auxiliary token revoked")
    current = next(token for token in tokens if token["is_current"])
    await client.socket.send_json(
        {
            "id": client.next_id,
            "type": "auth/delete_refresh_token",
            "refresh_token_id": current["id"],
        }
    )
    # HA may close this websocket as soon as its current token is removed.
    await asyncio.sleep(0.2)


async def cleanup(admin, user, session):
    await revoke(user, "user")
    await revoke(admin, "admin")
    for label, token in (("admin", ADMIN_TOKEN), ("user", USER_TOKEN)):
        async with session.ws_connect(URL) as socket:
            require(
                (await socket.receive_json()).get("type") == "auth_required",
                f"{label} revocation challenge",
            )
            await socket.send_json({"type": "auth", "access_token": token})
            require(
                (await socket.receive_json()).get("type") == "auth_invalid",
                f"{label} token revoked",
            )
    print("I1 cleanup PASS: both dedicated users' test tokens revoked")


async def main():
    require(PHASE in ("before_restart", "after_restart", "cleanup"), "phase")
    require(ADMIN_TOKEN and USER_TOKEN, "tokens supplied as environment variables")
    async with aiohttp.ClientSession() as session:
        admin = await connect(session, ADMIN_TOKEN)
        user = await connect(session, USER_TOKEN)
        try:
            if PHASE == "before_restart":
                await before_restart(admin, user)
            elif PHASE == "after_restart":
                await after_restart(admin)
            else:
                await cleanup(admin, user, session)
        finally:
            await user.socket.close()
            await admin.socket.close()


if __name__ == "__main__":
    asyncio.run(main())
