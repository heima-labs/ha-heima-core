"""I5c lab acceptance: how Heima classifies each way of commanding a registered light.

Run from the repository root: `.venv-v3/bin/python -m tests.v3.live_ha.manual_origin_probe`.
The lab light `light.heima_v3_lab_device` (probe component) confirms commands after a
configurable delay, so HA core keeps the call context (within 5 s) or drops it (beyond).
For every path the probe records the HA edge context and the calls sharing it, then reads
Heima's committed facts for that time window (actuator state origin, manual-control actor).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from tests.v3.live_ha import lab_session
from tests.v3.live_ha.i3_prepare_composition import change_set as i3_change_set

LIGHT = "light.heima_v3_lab_device"
LATE = 7.0


def add_probe_paths(configuration: str) -> str:
    """Add the device light, one script, one scene and one automation for the lab light."""
    return (
        configuration
        + f"""
light:
  - platform: heima_v3_lab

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


def first_start_change_set(person_id: str, resident_user_id: str) -> dict[str, Any]:
    """The I3 Room with its light bound to the lab device, plus the resident Person."""
    requested = i3_change_set()
    for item in requested["edits"]:
        if item["object_id"] == "lab_light":
            item["payload"]["entity_id"] = LIGHT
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


FIRST_START = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    await admin.wait(lambda: admin.entity("heima_v3_health"), "health entity")

    async def light_loaded():
        return any(x["entity_id"] == args["light"] for x in await admin.cmd("get_states"))
    try:
        await admin.wait(light_loaded, "lab device light", timeout=60)
    except AssertionError:
        logs = await admin.cmd("system_log/list")
        raise AssertionError(json.dumps([
            (x.get("name"), x.get("message")) for x in logs
            if "heima_v3_lab" in json.dumps(x) or "light" in str(x.get("name"))])[:1500])
    preview = await admin.cmd("heima/v3/change_set/preview", change_set=args["change_set"])
    assert not preview["errors"], json.dumps(preview["errors"])[:900]
    applied = await admin.cmd("heima/v3/change_set/apply", change_set=args["change_set"],
                              impact_fingerprint=preview["impact_fingerprint"],
                              operation_id="heima-v3-i5c-first-start")
    return {"generation_id": applied["composed_generation_id"]}
"""

PROBE = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    events = await connect(args["admin"])
    await admin.wait(lambda: admin.is_state("heima_v3_health", "ok"), "health ok", timeout=90)
    light = {"entity_id": args["light"]}
    log = []
    await events.ws.send_json({"id": 1, "type": "subscribe_events"})
    assert (await events.ws.receive_json())["success"]

    async def pump():
        while True:
            message = await events.ws.receive_json()
            if message.get("type") == "event":
                log.append(message["event"])
    task = asyncio.create_task(pump())

    async def lab(service, **data):
        await admin.cmd("call_service", domain="heima_v3_lab", service=service, service_data=data)

    async def received():
        reply = await admin.cmd("call_service", domain="heima_v3_lab", service="received_commands",
                                service_data={}, return_response=True)
        return reply["response"]["received"]

    def who(user_id):
        if user_id is None:
            return None
        return {args["admin_id"]: "admin", args["resident_id"]: "resident"}.get(user_id, "other")

    async def observe(name, action, delay=0.0, start_on=False):
        await lab("set_confirmation_delay", seconds=0)
        await admin.cmd("call_service", domain="input_boolean", service="turn_off",
                        service_data={"entity_id": "input_boolean.heima_v3_probe"})
        await admin.cmd("call_service", domain="light",
                        service="turn_on" if start_on else "turn_off", service_data=light)
        await asyncio.sleep(6.0)
        await lab("set_confirmation_delay", seconds=delay)
        before = len(await received())
        start, mark = time.time(), len(log)
        try:
            await action()
        except AssertionError as error:
            return {"path": name, "error": str(error)[:160]}
        await asyncio.sleep(delay + 3.0)
        end, window = time.time(), log[mark:]
        edges = [e for e in window if e["event_type"] == "state_changed"
                 and e["data"]["entity_id"] == args["light"]
                 and (e["data"].get("old_state") or {}).get("state")
                 != (e["data"].get("new_state") or {}).get("state")]
        result = {"path": name, "delay_s": delay, "start": start, "end": end,
                  "device_received": (await received())[before:]}
        if not edges:
            return {**result, "edge": None}
        context = edges[0]["context"]
        result["edge"] = {
            "to": edges[0]["data"]["new_state"]["state"],
            "user": who(context["user_id"]),
            "has_parent": context["parent_id"] is not None,
            "calls_in_context": [
                {"domain": e["data"]["domain"], "service": e["data"]["service"]}
                for e in window if e["event_type"] == "call_service"
                and e["context"]["id"] == context["id"]],
        }
        return result

    def call(client, domain, service, **data):
        return lambda: client.cmd("call_service", domain=domain, service=service,
                                  service_data=data)

    def assist():
        return resident.cmd("conversation/process", text="turn on heima v3 lab device",
                            language="en")

    automation = call(admin, "input_boolean", "turn_on",
                      entity_id="input_boolean.heima_v3_probe")
    results = []
    for name, action, delay, start_on in (
        ("dashboard_admin", call(admin, "light", "turn_on", **light), 0.0, False),
        ("dashboard_resident", call(resident, "light", "turn_on", **light), 0.0, False),
        ("toggle_resident", call(resident, "light", "toggle", **light), 0.0, False),
        ("homeassistant_turn_on_resident",
         call(resident, "homeassistant", "turn_on", **light), 0.0, False),
        ("assist_resident", assist, 0.0, False),
        ("script_resident", call(resident, "script", "heima_probe_light_on"), 0.0, False),
        ("scene_resident",
         call(resident, "scene", "turn_on", entity_id="scene.heima_probe_scene"), 0.0, False),
        ("automation", automation, 0.0, False),
        ("device_update", call(resident, "heima_v3_lab", "device_update", on=True), 0.0, False),
        ("device_update_off",
         call(resident, "heima_v3_lab", "device_update", on=False), 0.0, True),
        ("automation_late", automation, args["late"], False),
        ("dashboard_resident_late", call(resident, "light", "turn_on", **light),
         args["late"], False),
        ("script_resident_late", call(resident, "script", "heima_probe_light_on"),
         args["late"], False),
        ("brightness_0_resident",
         call(resident, "light", "turn_on", brightness=0, **light), 0.0, True),
        ("brightness_0_resident_late",
         call(resident, "light", "turn_on", brightness=0, **light), args["late"], True),
    ):
        results.append(await observe(name, action, delay, start_on))
    task.cancel()
    return {"results": results}
"""


def _find(value: Any, key: str) -> Any:
    """The first value stored under `key` anywhere in a decoded fact."""
    if isinstance(value, dict):
        if key in value:
            return value[key]
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            found = _find(item, key)
            if found is not None:
                return found
    return None


def heima_facts(roles: dict[str, str]) -> list[dict[str, Any]]:
    """Committed facts about the lab light, with user ids replaced by lab roles."""
    with sqlite3.connect(f"file:{lab_session.DATABASE}?mode=ro", uri=True) as db:
        rows = db.execute("SELECT fact_bytes FROM cycle_facts_v1").fetchall()
    facts = []
    for (raw,) in rows:
        fact = json.loads(bytes(raw))
        if _find(fact, "actuator_id") != "lab_light":
            continue
        text = json.dumps(fact)
        for secret, role in roles.items():
            text = text.replace(secret, role)
        fact = json.loads(text)
        facts.append(
            {
                "when": datetime.fromisoformat(_find(fact, "when")).timestamp(),
                "fact_type": _find(fact, "fact_type"),
                "power": _find(fact, "power"),
                "origin": _find(fact, "origin"),
                "actor_type": _find(fact, "actor_type"),
                "user_actor": _find(fact, "user_actor"),
            }
        )
    return facts


def main() -> None:
    with lab_session.lab_session(configure=add_probe_paths, prefix="heima-i5c") as lab:
        request = first_start_change_set(lab.person_id, lab.resident.user_id)
        lab.in_container(
            "first start",
            FIRST_START,
            {"admin": lab.admin.access_token, "change_set": request, "light": LIGHT},
        )
        lab.run("activate composition", lab_session.COMPOSE + ["restart"])
        lab_session.wait_ready()
        observed = lab.in_container(
            "I5c probe",
            PROBE,
            {
                **lab.tokens(),
                "light": LIGHT,
                "late": LATE,
                "admin_id": lab.admin.user_id,
                "resident_id": lab.resident.user_id,
            },
        )
        roles = {
            lab.admin.user_id: "admin",
            lab.resident.user_id: "resident",
            lab.person_id: "resident_person",
        }
        facts = heima_facts(roles)
        for result in observed["results"]:
            start, end = result.pop("start", None), result.pop("end", None)
            if start is not None:
                result["heima"] = [
                    {k: v for k, v in fact.items() if k != "when" and v is not None}
                    for fact in facts
                    if start <= fact["when"] <= end
                ]
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
