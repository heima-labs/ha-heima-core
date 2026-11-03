"""I5c lab evidence for CA4-177 and the CA4-173 self-check.

Run from the repository root:
`.venv-v3/bin/python -m tests.v3.live_ha.manual_ingress_selfcheck_probe`. The I4i composition's
entry Reaction, bound to the probe's delayed light, is promoted and consented. First the device
confirms Heima's `light.turn_on` after 20 s, past the pending-apply window: rule 3 claims the
queued Heima call (CA4-177, expected `heima`). Then the probe component hides `light`
call_service events, so Heima's next call is not observed. Expected: the warning once, that edge
still `heima`, and a later resident dashboard edge `unknown` with no manual-control.
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime

from tests.v3.live_ha import lab_session
from tests.v3.live_ha.i4i_acceptance import (
    FIRST_START_OPERATION,
    PRECHECK,
    _reaction_generation,
    add_aux_motion,
    first_start_change_set,
)
from tests.v3.live_ha.manual_origin_probe import heima_facts

LIGHT = "light.heima_v3_lab_device"
LATE_HEIMA = 20.0  # beyond the 10 s pending-apply window, within the 120 s call memory
WARNING = "call was not observed as call_service"


def configure(configuration: str) -> str:
    return add_aux_motion(configuration) + "\nlight:\n  - platform: heima_v3_lab\n"


SELF_CHECK = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    room, house = "heima_v3_occupancy_room_lab_room", "heima_v3_occupancy_casa"
    reaction = "heima_v3_automation_lab_entry_on"
    await admin.wait(lambda: admin.is_state("heima_v3_health", "ok"), "health ok", timeout=90)
    await admin.wait(lambda: admin.is_state(reaction, "trial"), "Reaction trial")
    for source in ("input_boolean.heima_v3_aux_motion", "input_boolean.heima_v3_motion",
                   "input_boolean.heima_v3_casa_motion"):
        await admin.set_input(source, False)
    await admin.wait(lambda: admin.is_state(room, "off"), "room absent")
    await admin.wait(lambda: admin.is_state(house, "off"), "house absent")
    staged = await admin.cmd("heima/v3/consent_authority/stage", operation_id="i5c-stage",
                             correlation_id="i5c", expected_authority_generation_id=None,
                             person_ids=[args["person_id"]], dispositions=[])
    assert staged["outcome"] == "applied", staged["outcome"]
    promoted = await admin.cmd("heima/v3/reactions/promote", operation_id="i5c-promote",
                               correlation_id="i5c", reaction_id="lab_entry_on",
                               expected_configuration_generation_id=args["reaction_generation"],
                               expected_authority_transition_id=None)
    assert promoted["outcome"] == "applied", promoted["outcome"]
    await admin.wait(lambda: admin.is_state(reaction, "awaiting_consent"), "awaiting consent")
    consent = await resident.cmd("heima/v3/reactions/set_consent", operation_id="i5c-consent",
                                 correlation_id="i5c", reaction_id="lab_entry_on",
                                 expected_configuration_generation_id=args["reaction_generation"],
                                 expected_authority_transition_id=promoted["resulting_ref"],
                                 household_consent=True)
    assert consent["outcome"] == "applied", consent["outcome"]
    await admin.wait(lambda: admin.is_state(reaction, "automatic"), "Reaction automatic")

    async def light_is(value):
        states = await admin.cmd("get_states")
        return any(x["entity_id"] == args["light"] and x["state"] == value for x in states)

    async def suppress(on):
        await admin.cmd("call_service", domain="heima_v3_lab",
                        service="suppress_light_call_events", service_data={"on": on})

    async def lab(service, **data):
        await admin.cmd("call_service", domain="heima_v3_lab", service=service, service_data=data)

    await lab("set_confirmation_delay", seconds=args["late"])
    late_start = time.time()
    await admin.set_input("input_boolean.heima_v3_casa_motion", True)
    await admin.set_input("input_boolean.heima_v3_motion", True)
    await admin.wait(lambda: light_is("on"), "late Heima confirmation", timeout=args["late"] + 20)
    await asyncio.sleep(3.0)
    late_end = time.time()
    await lab("set_confirmation_delay", seconds=0)
    await admin.set_input("input_boolean.heima_v3_motion", False)
    await admin.wait(lambda: admin.is_state(room, "off"), "room absent again")
    reset_start = time.time()
    await resident.cmd("call_service", domain="light", service="turn_off",
                       service_data={"entity_id": args["light"]})
    await admin.wait(lambda: light_is("off"), "resident reset")
    await asyncio.sleep(3.0)
    reset_end = time.time()
    await asyncio.sleep(args["hold_s"] + 10)  # the resident's manual hold must expire first
    admin = await connect(args["admin"])  # an idle websocket is closed during the wait
    resident = await connect(args["resident"])

    await suppress(True)
    heima_start = time.time()
    await admin.set_input("input_boolean.heima_v3_motion", True)
    await admin.wait(lambda: light_is("on"), "Heima turned the light on")
    await asyncio.sleep(3.0)
    heima_end = time.time()
    await suppress(False)
    manual_start = time.time()
    await resident.cmd("call_service", domain="light", service="turn_off",
                       service_data={"entity_id": args["light"]})
    await admin.wait(lambda: light_is("off"), "resident turned the light off")
    await asyncio.sleep(3.0)
    return {"late_heima": [late_start, late_end], "resident_reset": [reset_start, reset_end],
            "heima": [heima_start, heima_end],
            "manual": [manual_start, time.time()]}
"""


def main() -> None:
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    with lab_session.lab_session(configure=configure, prefix="heima-i5c-selfcheck") as lab:
        request = first_start_change_set(lab.person_id, lab.resident.user_id)
        for item in request["edits"]:
            if item["object_id"] == "lab_light":
                item["payload"]["entity_id"] = LIGHT
                hold_s = item["payload"]["hold_duration"]
        lab.in_container(
            "first start",
            PRECHECK,
            {
                "admin": lab.admin.access_token,
                "change_set": request,
                "operation_id": FIRST_START_OPERATION,
            },
        )
        lab.run("activate staged Reactions", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        windows = lab.in_container(
            "I5c self-check",
            SELF_CHECK,
            {
                **lab.tokens(),
                "light": LIGHT,
                "late": LATE_HEIMA,
                "hold_s": hold_s,
                "person_id": lab.person_id,
                "reaction_generation": _reaction_generation(),
            },
        )
        logs = subprocess.run(
            ["docker", "logs", "--since", started, lab_session.CONTAINER],
            text=True,
            capture_output=True,
        )
        roles = {lab.admin.user_id: "admin", lab.resident.user_id: "resident"}
        facts = heima_facts(roles)
        result = {
            "warnings": (logs.stdout + logs.stderr).count(WARNING),
            **{
                phase: [
                    {k: v for k, v in fact.items() if k != "when" and v is not None}
                    for fact in facts
                    if start <= fact["when"] <= end
                ]
                for phase, (start, end) in windows.items()
            },
        }
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
