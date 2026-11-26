"""I4b websocket acceptance on isolated HA V3; admin token enters via env only."""

import asyncio
import json
import os

import aiohttp

URL = os.environ.get("HEIMA_V3_LAB_WS_URL", "ws://127.0.0.1:18823/api/websocket")
TOKEN = os.environ.get("HEIMA_V3_LAB_ADMIN_TOKEN")
PHASE = os.environ.get("HEIMA_V3_LAB_PHASE", "before")
OPERATION_ID = "heima-v3-i4b-first-start"


def change_set():
    return json.loads(os.environ["HEIMA_V3_LAB_BASE_CHANGE_SET"])


def edit(kind, object_id, payload):
    return {
        "owner_layer": "layer2",
        "object_kind": kind,
        "object_id": object_id,
        "operation": "add",
        "expected_fingerprint": None,
        "payload": payload,
    }


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(f"I4b lab assertion failed: {label}")


class Client:
    def __init__(self, socket: aiohttp.ClientWebSocketResponse) -> None:
        self.socket = socket
        self.next_id = 1

    async def command(self, kind: str, **fields: object) -> dict[str, object]:
        message_id = self.next_id
        self.next_id += 1
        await self.socket.send_json({"id": message_id, "type": kind, **fields})
        response = await asyncio.wait_for(self.socket.receive_json(), timeout=20)
        require(response.get("id") == message_id and response.get("type") == "result", kind)
        return response


def candidate() -> dict[str, object]:
    requested = change_set()
    actuator = next(item for item in requested["edits"] if item["object_id"] == "lab_light")
    actuator["payload"]["hold_duration"] = {"seconds": 1800}
    room = {"scope": "room", "room_id": "lab_room", "zone_id": None, "room_ids": None}
    profile = {
        **edit(
            "guard_profile",
            "lab_occupancy",
            {
                "guard_profile_id": "lab_occupancy",
                "subject": room,
                "bindings": [
                    {
                        "capability": {"capability_id": "occupancy", "version": "1"},
                        "canonical_binding": {
                            "fact_type": "occupancy",
                            "where": {
                                "scope": "casa",
                                "room_id": None,
                                "zone_id": None,
                                "room_ids": None,
                            },
                        },
                    }
                ],
            },
        ),
        "owner_layer": "layer5",
    }
    reaction = {
        **edit(
            "reaction",
            "lab_lights",
            {
                "reaction_id": "lab_lights",
                "reaction_descriptor_id": "routine.actuation_bundle",
                "reaction_descriptor_version": "1",
                "relation_profile": None,
                "subject": room,
                "display_name": None,
                "group_label": None,
                "canonical_descriptor_configuration": {
                    "trigger": {
                        "kind": "state_transition",
                        "fact_type": "occupancy",
                        "where": room,
                        "from_value": "absent",
                        "to_value": "present",
                    },
                    "canonical_envelope": {
                        "axes": [],
                        "supported_cells": [
                            {"axis_values": [], "support": None, "calibrated": None}
                        ],
                    },
                    "bundle": [
                        {
                            "actuator_id": "lab_light",
                            "controlled_channel": "on_off",
                            "action_intent": "light_state",
                            "parameters": {"power": True},
                        }
                    ],
                    "guard_profile_id": "lab_occupancy",
                    "timing_path_id": None,
                    "maximum_delay_seconds": None,
                },
            },
        ),
        "owner_layer": "layer5",
    }
    requested["edits"].extend((profile, reaction))
    requested["edits"].sort(
        key=lambda item: (item["owner_layer"], item["object_kind"], item["object_id"])
    )
    return requested


async def run() -> None:
    require(bool(TOKEN), "admin token supplied in environment")
    async with aiohttp.ClientSession() as session, session.ws_connect(URL) as socket:
        require(
            (await socket.receive_json()).get("type") == "auth_required",
            "challenge",
        )
        await socket.send_json({"type": "auth", "access_token": TOKEN})
        require((await socket.receive_json()).get("type") == "auth_ok", "authentication")
        client = Client(socket)
        if PHASE == "cleanup":
            listed = await client.command("auth/refresh_tokens")
            require(listed["success"], "refresh-token listing")
            tokens = listed["result"]
            for item in tokens:
                if item["is_current"]:
                    continue
                deleted = await client.command(
                    "auth/delete_refresh_token", refresh_token_id=item["id"]
                )
                require(deleted["success"], "auxiliary token revocation")
            current = next(item for item in tokens if item["is_current"])
            await socket.send_json(
                {
                    "id": client.next_id,
                    "type": "auth/delete_refresh_token",
                    "refresh_token_id": current["id"],
                }
            )
            await asyncio.sleep(0.2)
            print("I4b lab token cleanup PASS")
            return
        requested = candidate()
        if PHASE == "before":
            preview = await client.command("heima/v3/change_set/preview", change_set=requested)
            require(preview["success"] and preview["result"]["errors"] == [], "preview")
            reviewed = preview["result"]["impact_fingerprint"]
            stale = {**requested, "base_composed_generation_id": "stale"}
            rejected = await client.command(
                "heima/v3/change_set/apply",
                change_set=stale,
                impact_fingerprint=reviewed,
                operation_id="i4b-stale-base",
            )
            require(not rejected["success"], "stale base rejected")
            applied = await client.command(
                "heima/v3/change_set/apply",
                change_set=requested,
                impact_fingerprint=reviewed,
                operation_id=OPERATION_ID,
            )
            require(applied["success"], "apply")
            generation_id = applied["result"]["composed_generation_id"]
        else:
            listing = await client.command("heima/v3/objects/list", object_kind="reaction")
            require(
                listing["success"],
                f"post-restart list ({listing.get('error', {}).get('code')})",
            )
            generation_id = listing["result"]["composed_generation_id"]
        reaction = await client.command(
            "heima/v3/objects/get", object_kind="reaction", object_id="lab_lights"
        )
        require(reaction["success"], "reaction query")
        require(
            reaction["result"]["composed_generation_id"] == generation_id
            and reaction["result"]["object"]["definition"]["execution_mode"] == "notification_only",
            "staged notification-only Reaction",
        )
        profile = await client.command(
            "heima/v3/objects/get",
            object_kind="guard_profile",
            object_id="lab_occupancy",
        )
        require(profile["success"] and profile["result"]["object"] is not None, "guard")
        print(f"I4b {PHASE} PASS: direct Reaction and guard profile, no command path")


if __name__ == "__main__":
    asyncio.run(run())
