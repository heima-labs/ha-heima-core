"""S3 guided websocket sequence in the isolated HA V3 laboratory.

Run with `.venv-v3/bin/python -m tests.v3.live_ha.s3_guided_sequence`.
The lab session restores its configuration and revokes temporary credentials.
"""

from __future__ import annotations

import json

from tests.v3.live_ha import lab_session
from tests.v3.live_ha.i4i_acceptance import (
    _reaction_generation,
    add_aux_motion,
    first_start_change_set,
    successor_change_sets,
)

APPLY_STEP = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    before = await admin.cmd("heima/v3/session")
    assert before["composed_generation_id"] == args["base"]
    change_set = {"base_composed_generation_id": args["base"], "edits": args["edits"]}
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=change_set)
    assert not preview["errors"], [x.get("code") for x in preview["errors"]]
    applied = await admin.cmd("heima/v3/change_set/apply", change_set=change_set,
                              impact_fingerprint=preview["impact_fingerprint"],
                              operation_id=args["operation_id"])
    generation = applied["composed_generation_id"]
    assert generation != args["base"]
    for edit in args["edits"]:
        result = await admin.cmd("heima/v3/objects/get", object_kind=edit["object_kind"],
                                 object_id=edit["object_id"])
        assert result["composed_generation_id"] == generation
        assert result["object"]["object_id"] == edit["object_id"]
    return {"step": args["operation_id"], "applied": len(args["edits"]),
            "generation_advanced": True, "generation": generation}
"""


GOVERNANCE = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    await admin.wait(lambda: admin.entity("heima_v3_automation_lab_entry_on"), "Reaction entity")
    stage = await admin.cmd("heima/v3/consent_authority/stage", operation_id="s3-stage",
                            correlation_id="s3", expected_authority_generation_id=None,
                            person_ids=[args["person_id"]], dispositions=[])
    assert stage["outcome"] == "applied"
    promoted = await admin.cmd("heima/v3/reactions/promote", operation_id="s3-promote",
                               correlation_id="s3", reaction_id="lab_entry_on",
                               expected_configuration_generation_id=args["reaction_generation"],
                               expected_authority_transition_id=None)
    assert promoted["outcome"] == "applied"
    consent = await resident.cmd("heima/v3/reactions/set_consent", operation_id="s3-consent",
                                 correlation_id="s3", reaction_id="lab_entry_on",
                                 expected_configuration_generation_id=args["reaction_generation"],
                                 expected_authority_transition_id=promoted["resulting_ref"],
                                 household_consent=True)
    assert consent["outcome"] == "applied"
    return {"authority_staged": True, "promoted": True, "consented": True}
"""


EDIT_STEP = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    generation = args["base"]
    for operation, edits in (("rename", args["rename"]), ("remove", args["remove"])):
        change_set = {"base_composed_generation_id": generation, "edits": edits}
        preview = await admin.cmd("heima/v3/change_set/preview", change_set=change_set)
        assert not preview["errors"], [x.get("code") for x in preview["errors"]]
        applied = await admin.cmd("heima/v3/change_set/apply", change_set=change_set,
                                  impact_fingerprint=preview["impact_fingerprint"],
                                  operation_id="s3-" + operation)
        assert applied["composed_generation_id"] != generation
        generation = applied["composed_generation_id"]
        if operation == "rename":
            room = await admin.cmd("heima/v3/objects/get", object_kind="room", object_id="lab_room")
            assert room["object"]["definition"]["$fields"]["display_name"] == "Lounge", room
        else:
            for kind, object_id in (("room", "lab_aux"), ("sensor", "lab_aux_motion"),
                                    ("fusion_rule", "lab_aux_physical")):
                missing = await admin.cmd("heima/v3/objects/get", object_kind=kind, object_id=object_id)
                assert missing["composed_generation_id"] == generation
                assert missing["object"] is None, (kind, object_id, missing)
    return {"rename_applied": True, "removal_applied": True, "generation": generation}
"""


def main() -> None:
    with lab_session.lab_session(configure=add_aux_motion, prefix="heima-s3") as lab:
        requested = first_start_change_set(lab.person_id, lab.resident.user_id)
        edits = requested["edits"]
        groups = (
            ("rooms", [edit for edit in edits if edit["object_kind"] == "room"]),
            (
                "devices",
                [
                    edit
                    for edit in edits
                    if edit["object_kind"] in {"sensor", "actuator", "fusion_rule"}
                ],
            ),
            (
                "people_reactions",
                [
                    edit
                    for edit in edits
                    if edit["object_kind"] in {"person", "guard_profile", "reaction"}
                ],
            ),
        )
        assert sum(len(group) for _, group in groups) == len(edits)
        base = None
        for name, group in groups:
            result = lab.in_container(
                name,
                APPLY_STEP,
                {
                    "admin": lab.admin.access_token,
                    "base": base,
                    "edits": group,
                    "operation_id": "s3-" + name,
                },
            )
            base = result.pop("generation")
            print(json.dumps(result), flush=True)
        lab.run("activate Reaction entity", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        result = lab.in_container(
            "promotion and consent",
            GOVERNANCE,
            {
                **lab.tokens(),
                "person_id": lab.person_id,
                "reaction_generation": _reaction_generation(),
            },
        )
        print(json.dumps(result), flush=True)
        rename, remove = successor_change_sets(requested, base)
        result = lab.in_container(
            "rename and removal",
            EDIT_STEP,
            {
                "admin": lab.admin.access_token,
                "base": base,
                "rename": rename["edits"],
                "remove": remove["edits"],
            },
        )
        result.pop("generation")
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
