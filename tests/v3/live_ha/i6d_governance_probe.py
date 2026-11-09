"""I6d role-filtered governance reads and immediate commands in the isolated HA lab."""

from __future__ import annotations

import json

from tests.v3.live_ha import lab_session
from tests.v3.live_ha.i4i_acceptance import first_start_change_set
from tests.v3.live_ha.s3_guided_sequence import APPLY_STEP

GOVERNANCE = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    await admin.wait(lambda: admin.entity("heima_v3_automation_lab_entry_on"), "Reaction entity")
    first = await admin.cmd("heima/v3/overview")
    item = next(x for x in first["automations"] if x["reaction_id"] == "lab_entry_on")
    assert item["mode"] == "notification_only", item
    assert item["authority_transition_id"] is None, item
    assert first["consent_authority"] == {
        "authority_generation_id": None, "person_ids": [], "current_grants": []}, first
    promoted = await admin.cmd("heima/v3/reactions/promote", operation_id="i6d-promote",
                               correlation_id="i6d", reaction_id=item["reaction_id"],
                               expected_configuration_generation_id=item["configuration_generation_id"],
                               expected_authority_transition_id=item["authority_transition_id"])
    assert promoted["outcome"] == "applied", promoted
    stale = await admin.cmd("heima/v3/reactions/promote", operation_id="i6d-stale",
                            correlation_id="i6d", reaction_id=item["reaction_id"],
                            expected_configuration_generation_id=item["configuration_generation_id"],
                            expected_authority_transition_id=item["authority_transition_id"])
    assert stale["outcome"] == "rejected", stale
    authority = first["consent_authority"]
    staged = await admin.cmd("heima/v3/consent_authority/stage", operation_id="i6d-stage",
                             correlation_id="i6d",
                             expected_authority_generation_id=authority["authority_generation_id"],
                             person_ids=[args["person_id"]], dispositions=[])
    assert staged["outcome"] == "applied", staged
    current = await admin.cmd("heima/v3/overview")
    assert current["consent_authority"]["authority_generation_id"] == staged["resulting_ref"]
    request = (await resident.cmd("heima/v3/todo"))["items"]
    assert len(request) == 1 and request[0]["reaction_id"] == "lab_entry_on", request
    granted = await resident.cmd("heima/v3/reactions/set_consent", operation_id="i6d-grant",
                                 correlation_id="i6d", reaction_id=request[0]["reaction_id"],
                                 expected_configuration_generation_id=request[0]["configuration_generation_id"],
                                 expected_authority_transition_id=request[0]["authority_transition_id"],
                                 household_consent=True)
    assert granted["outcome"] == "applied", granted
    assert (await resident.cmd("heima/v3/todo"))["items"] == []
    current = await admin.cmd("heima/v3/overview")
    grant = current["consent_authority"]["current_grants"][0]
    assert grant["granted_by_person_id"] == args["person_id"], grant
    resident_item = (await resident.cmd("heima/v3/overview"))["automations"][0]
    assert "consent_authority" not in await resident.cmd("heima/v3/overview")
    assert resident_item["authority_transition_id"] == granted["resulting_ref"]
    revoked = await resident.cmd("heima/v3/reactions/set_consent", operation_id="i6d-revoke",
                                 correlation_id="i6d", reaction_id=resident_item["reaction_id"],
                                 expected_configuration_generation_id=resident_item["configuration_generation_id"],
                                 expected_authority_transition_id=resident_item["authority_transition_id"],
                                 household_consent=False)
    assert revoked["outcome"] == "applied", revoked
    return {"promotion": promoted["outcome"], "stale": stale["outcome"],
            "authority": staged["outcome"], "consent": granted["outcome"],
            "revoke": revoked["outcome"]}
"""


def main() -> None:
    with lab_session.lab_session(prefix="heima-i6d") as lab:
        requested = first_start_change_set(lab.person_id, lab.resident.user_id)
        edits = requested["edits"]
        groups = (
            [edit for edit in edits if edit["object_kind"] == "room"],
            [
                edit
                for edit in edits
                if edit["object_kind"] in {"sensor", "actuator", "fusion_rule"}
            ],
            [edit for edit in edits if edit["object_kind"] == "person"],
            [edit for edit in edits if edit["object_kind"] in {"guard_profile", "reaction"}],
        )
        assert sum(map(len, groups)) == len(edits)
        base = None
        for name, group in zip(("rooms", "devices", "people", "automations"), groups):
            result = lab.in_container(
                name,
                APPLY_STEP,
                {
                    "admin": lab.admin.access_token,
                    "base": base,
                    "edits": group,
                    "operation_id": "i6d-" + name,
                },
            )
            base = result["generation"]
            print(json.dumps({"step": name, "applied": result["applied"]}), flush=True)
        lab.run("activate Reaction entity", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        result = lab.in_container(
            "governance",
            GOVERNANCE,
            {
                **lab.tokens(),
                "person_id": lab.person_id,
            },
        )
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
