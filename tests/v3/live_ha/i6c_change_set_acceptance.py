"""I6c preview, exact apply and stale-base check in the isolated HA V3 lab."""

from tests.v3.live_ha import lab_session

SCENARIO = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    for attempt in range(30):
        ready = await admin.raw("heima/v3/session")
        if ready["success"]:
            break
        assert ready["error"]["code"] == "unknown_command", ready
        await asyncio.sleep(0.5)
    else:
        raise AssertionError("Heima websocket registration timed out")
    edit = {"owner_layer": "layer2", "object_kind": "room", "object_id": "i6c_room",
            "operation": "add", "expected_fingerprint": None,
            "payload": {"room_id": "i6c_room", "ha_area_id": None,
                        "display_name": "I6c Room", "floor": 0, "enclosure": "interior"}}
    change_set = {"base_composed_generation_id": None, "edits": [edit]}
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=change_set)
    assert preview["errors"] == []
    assert preview["changes"] == [{
        "owner_layer": "layer2", "object_kind": "room", "object_id": "i6c_room",
        "operation": "add", "fields": [
            {"field_path": "/display_name", "old": None, "new": "I6c Room"},
            {"field_path": "/enclosure", "old": None, "new": "interior"},
            {"field_path": "/floor", "old": None, "new": 0},
            {"field_path": "/ha_area_id", "old": None, "new": None},
            {"field_path": "/room_id", "old": None, "new": "i6c_room"},
        ]}]
    applied = await admin.cmd("heima/v3/change_set/apply", change_set=change_set,
                              impact_fingerprint=None, operation_id="i6c-room")
    again = await admin.cmd("heima/v3/change_set/apply", change_set=change_set,
                            impact_fingerprint=None, operation_id="i6c-room")
    assert again == applied
    room = await admin.cmd("heima/v3/objects/get", object_kind="room", object_id="i6c_room")
    assert len(room["object"]["fingerprint"]) == 64
    stale = await admin.raw("heima/v3/change_set/preview", change_set=change_set)
    assert not stale["success"] and stale["error"]["code"] == "conflict"
    async with session.get("http://127.0.0.1:8123/heima_static/heima-panel-v3.js") as response:
        assert response.status == 200
        bundle = await response.read()
        assert b"beforeunload" in bundle and b"change_set/preview" in bundle
    return {"diff": "CA4-181/S2", "apply_retry": "same result",
            "stale_base": "conflict", "bundle": 200}
"""


if __name__ == "__main__":
    with lab_session.lab_session(prefix="heima-i6c") as lab:
        result = lab.in_container("I6c change set acceptance", SCENARIO, lab.tokens())
        print("I6c acceptance:", result, flush=True)
