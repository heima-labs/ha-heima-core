"""CA4-171 evidence: how HA attributes a light edge for each way of commanding it.

Run from the repository root: `.venv-v3/bin/python -m tests.v3.live_ha.manual_origin_probe`.
No Heima composition is installed. For every path the probe records the light's
state-changed context and every `call_service` event that shares its context id.
"""

from __future__ import annotations

import json

from tests.v3.live_ha import lab_session

LIGHT = "light.heima_v3_light"


def add_probe_paths(configuration: str) -> str:
    """Add one script, one scene and one automation that each turn the lab light on."""
    return (
        configuration
        + f"""
script:
  heima_probe_light_on:
    sequence:
      - action: light.turn_on
        target:
          entity_id: {LIGHT}

scene:
  - name: Heima probe scene
    entities:
      {LIGHT}: "on"

automation:
  - alias: Heima probe automation
    triggers:
      - trigger: state
        entity_id: input_boolean.heima_v3_probe
        to: "on"
    actions:
      - action: light.turn_on
        target:
          entity_id: {LIGHT}
"""
    )


PROBE = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    events = await connect(args["admin"])
    log = []
    await events.ws.send_json({"id": 1, "type": "subscribe_events"})
    assert (await events.ws.receive_json())["success"]

    async def pump():
        while True:
            message = await events.ws.receive_json()
            if message.get("type") == "event":
                log.append(message["event"])
    task = asyncio.create_task(pump())

    async def light_off():
        await admin.cmd("call_service", domain="light", service="turn_off",
                        service_data={"entity_id": args["light"]})
        await admin.cmd("call_service", domain="input_boolean", service="turn_off",
                        service_data={"entity_id": "input_boolean.heima_v3_probe"})
        await asyncio.sleep(1.0)

    async def observe(name, action):
        await light_off()
        start = len(log)
        await action()
        await asyncio.sleep(2.0)
        window = log[start:]
        edges = [e for e in window if e["event_type"] == "state_changed"
                 and e["data"]["entity_id"] == args["light"]
                 and (e["data"].get("new_state") or {}).get("state") == "on"]
        if not edges:
            return {"path": name, "edge": None}
        context = edges[0]["context"]
        calls = [{"domain": e["data"]["domain"], "service": e["data"]["service"],
                  "target": e["data"].get("service_data", {}).get("entity_id")}
                 for e in window if e["event_type"] == "call_service"
                 and e["context"]["id"] == context["id"]]
        return {"path": name, "edge_context": {
                    "user": None if context["user_id"] is None else
                            ("admin" if context["user_id"] == args["admin_id"] else
                             "resident" if context["user_id"] == args["resident_id"] else "other"),
                    "has_parent": context["parent_id"] is not None},
                "calls_in_context": calls}

    results = []
    light = {"entity_id": args["light"]}
    results.append(await observe("dashboard_admin", lambda: admin.cmd(
        "call_service", domain="light", service="turn_on", service_data=light)))
    results.append(await observe("dashboard_resident", lambda: resident.cmd(
        "call_service", domain="light", service="turn_on", service_data=light)))
    results.append(await observe("light_toggle_resident", lambda: resident.cmd(
        "call_service", domain="light", service="toggle", service_data=light)))
    results.append(await observe("homeassistant_turn_on_resident", lambda: resident.cmd(
        "call_service", domain="homeassistant", service="turn_on", service_data=light)))
    results.append(await observe("script_resident", lambda: resident.cmd(
        "call_service", domain="script", service="heima_probe_light_on")))
    results.append(await observe("scene_resident", lambda: resident.cmd(
        "call_service", domain="scene", service="turn_on",
        service_data={"entity_id": "scene.heima_probe_scene"})))
    results.append(await observe("automation_trigger", lambda: admin.cmd(
        "call_service", domain="input_boolean", service="turn_on",
        service_data={"entity_id": "input_boolean.heima_v3_probe"})))
    results.append(await observe("device_side_change", lambda: resident.cmd(
        "call_service", domain="input_boolean", service="turn_on",
        service_data={"entity_id": "input_boolean.heima_v3_light"})))
    try:
        results.append(await observe("assist_resident", lambda: resident.cmd(
            "conversation/process", text="turn on heima v3 light", language="en")))
    except AssertionError as error:
        results.append({"path": "assist_resident", "error": str(error)[:120]})
    task.cancel()
    return {"results": results}
"""


def main() -> None:
    with lab_session.lab_session(configure=add_probe_paths, prefix="heima-probe") as lab:
        result = lab.in_container(
            "manual-origin probe",
            PROBE,
            {
                **lab.tokens(),
                "light": LIGHT,
                "admin_id": lab.admin.user_id,
                "resident_id": lab.resident.user_id,
            },
        )
        print(json.dumps(result, indent=1), flush=True)


if __name__ == "__main__":
    main()
