"""Add one administrator recipient in the isolated HA V3 lab."""

from tests.v3.live_ha import lab_session

SCENARIO = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    for _ in range(30):
        ready = await admin.raw("heima/v3/session")
        if ready["success"]:
            break
        await asyncio.sleep(0.5)
    else:
        raise AssertionError("Heima websocket registration timed out")
    schema = await admin.cmd("heima/v3/forms/schema", object_kind="recipient")
    fields = {item["field_path"]: item for item in schema["fields"]}
    assert fields["/ha_person_id"]["picker"]["registry"] == "person"
    service = next(item for item in fields["/endpoints"]["item_fields"]
                   if item["field_path"] == "/service")
    assert service["widget"] == "choice"
    edit = {"owner_layer": "layer6", "object_kind": "recipient", "object_id": "lab_admin",
            "operation": "add", "expected_fingerprint": None,
            "payload": {"recipient_id": "lab_admin", "ha_person_id": None,
                        "endpoints": [], "administrator": True}}
    change_set = {"base_composed_generation_id": None, "edits": [edit]}
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=change_set)
    assert preview["errors"] == [] and preview["impact"]["entries"] == []
    await admin.cmd("heima/v3/change_set/apply", change_set=change_set,
                    impact_fingerprint=None, operation_id="i8-n2-lab-add")
    listed = await admin.cmd("heima/v3/objects/list", object_kind="recipient")
    assert [item["object_id"] for item in listed["objects"]] == ["lab_admin"]
    received = await admin.cmd("heima/v3/objects/get", object_kind="recipient",
                               object_id="lab_admin")
    assert received["object"]["definition"] == edit["payload"]
    return {"recipient": "lab_admin", "impact": "empty", "object": "present"}
"""


if __name__ == "__main__":
    with lab_session.lab_session(prefix="heima-i8-n2") as lab:
        result = lab.in_container("I8 N2 recipient add", SCENARIO, lab.tokens())
        print("I8 N2 lab:", result, flush=True)
