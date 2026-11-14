"""Reusable isolated HA V3 lab session with unconditional credential and config cleanup.

Credentials live only in this process's memory. Every lab run backs up the isolated
`config` directory, starts from a fresh Heima V3 database, creates one temporary admin
and one temporary non-admin resident with a linked HA Person, adds the Heima entry
through its config flow, and on exit revokes both
tokens, deletes the temporary users and Person, restores the original config byte for
byte, restarts the lab and verifies that both tokens are rejected. Nothing secret is
printed, written to disk or committed.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[3]
LAB = Path(__file__).resolve().parent
CONFIG = LAB / "config"
DATABASE = CONFIG / "heima_v3.sqlite3"
COMPOSE = ["docker", "compose", "-f", str(LAB / "compose.yaml")]
CONTAINER = "heima-v3-lab-homeassistant-1"
URL = "http://127.0.0.1:18823"

# Websocket helpers executed inside the lab container, prepended to scenario code.
# A scenario defines `async def scenario(args, session, connect)`; `connect(token)`
# returns an authenticated `Client` with `cmd`, `registry`, `state`, `is_state`, `wait`.
CONTAINER_PRELUDE = r"""
import asyncio, json, sys, time
import aiohttp

class Client:
    def __init__(self, ws):
        self.ws = ws
        self.serial = 0

    async def raw(self, kind, **fields):
        self.serial += 1
        await self.ws.send_json({"id": self.serial, "type": kind, **fields})
        while True:
            reply = await self.ws.receive_json()
            if reply.get("id") == self.serial and reply.get("type") == "result":
                return reply

    async def cmd(self, kind, **fields):
        reply = await self.raw(kind, **fields)
        error = reply.get("error", {})
        assert reply["success"], (kind, error.get("code"), error.get("message"))
        return reply["result"]

    async def registry(self):
        return await self.cmd("config/entity_registry/list")

    async def entity(self, unique_id):
        return next((x for x in await self.registry() if x["unique_id"] == unique_id), None)

    async def state(self, unique_id):
        item = await self.entity(unique_id)
        if item is None:
            return None
        states = await self.cmd("get_states")
        return next((x for x in states if x["entity_id"] == item["entity_id"]), None)

    async def is_state(self, unique_id, value):
        item = await self.state(unique_id)
        return item if item and item["state"] == value else None

    async def set_input(self, entity_id, on):
        service = "turn_on" if on else "turn_off"
        await self.cmd("call_service", domain="input_boolean", service=service,
                       service_data={"entity_id": entity_id})

    @staticmethod
    async def wait(predicate, label, timeout=25):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            value = await predicate()
            if value:
                return value
            await asyncio.sleep(0.2)
        raise AssertionError("timeout: " + label)

async def _connect(session, token):
    ws = await session.ws_connect("ws://127.0.0.1:8123/api/websocket")
    assert (await ws.receive_json())["type"] == "auth_required"
    await ws.send_json({"type": "auth", "access_token": token})
    reply = await ws.receive_json()
    assert reply["type"] == "auth_ok", "lab token rejected"
    return Client(ws)

async def _main():
    args = json.load(sys.stdin)
    async with aiohttp.ClientSession() as session:
        result = await scenario(args, session, lambda token: _connect(session, token))
    print(json.dumps(result))
"""
CONTAINER_EPILOGUE = "\nasyncio.run(_main())\n"


@dataclass
class LabUser:
    username: str
    password: str
    access_token: str = ""
    refresh_token: str = ""
    user_id: str = ""


@dataclass
class LabSession:
    admin: LabUser
    resident: LabUser
    person_id: str = ""
    _secrets: list[str] = field(default_factory=list)

    def scrub(self, text: str) -> str:
        for secret in self._secrets:
            if secret:
                text = text.replace(secret, "[REDACTED]")
        return text

    def remember(self, *values: str) -> None:
        self._secrets.extend(value for value in values if value)

    def run(self, label: str, command: list[str]) -> str:
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        if result.returncode:
            raise RuntimeError(f"{label} failed: {self.scrub(result.stderr[-900:])}")
        return self.scrub(result.stdout.strip())

    def in_container(self, label: str, code: str, args: dict[str, Any]) -> Any:
        """Run one websocket scenario inside the container; arguments travel on stdin."""
        program = CONTAINER_PRELUDE + code + CONTAINER_EPILOGUE
        result = subprocess.run(
            ["docker", "exec", "-i", CONTAINER, "python", "-c", program],
            input=json.dumps(args),
            text=True,
            capture_output=True,
        )
        if result.returncode:
            raise RuntimeError(f"{label} failed: {self.scrub(result.stderr[-1200:])}")
        return json.loads(result.stdout.strip().splitlines()[-1])

    def tokens(self) -> dict[str, str]:
        return {"admin": self.admin.access_token, "resident": self.resident.access_token}


def wait_ready(timeout_s: float = 180.0) -> None:
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        try:
            with urlopen(URL + "/api/", timeout=2):
                return
        except HTTPError as error:
            if error.code in (401, 403):
                return
        except OSError:
            pass
        time.sleep(2)
    raise RuntimeError("Lab readiness timeout")


def config_fingerprint(path: Path) -> dict[str, str]:
    return {
        str(item.relative_to(path)): hashlib.sha256(item.read_bytes()).hexdigest()
        for item in sorted(path.rglob("*"))
        if item.is_file()
    }


def _request(path: str, payload: dict[str, Any], *, form: bool = False, token: str = "") -> Any:
    body = urlencode(payload).encode() if form else json.dumps(payload).encode()
    content = "application/x-www-form-urlencoded" if form else "application/json"
    headers = {"Content-Type": content}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(URL + path, body, headers)
    with urlopen(request, timeout=8) as response:
        return json.load(response)


def _login(user: LabUser) -> None:
    client = URL + "/"
    flow = _request(
        "/auth/login_flow",
        {"client_id": client, "handler": ["homeassistant", None], "redirect_uri": client},
    )
    result = _request(
        "/auth/login_flow/" + flow["flow_id"],
        {"client_id": client, "username": user.username, "password": user.password},
    )
    if result.get("type") != "create_entry":
        raise RuntimeError("Temporary lab login was denied")
    token = _request(
        "/auth/token",
        {"grant_type": "authorization_code", "code": result["result"], "client_id": client},
        form=True,
    )
    user.access_token = token["access_token"]
    user.refresh_token = token["refresh_token"]


def _add_heima(token: str) -> None:
    """Create the Heima entry through its config flow, as an administrator would."""
    flow = _request("/api/config/config_entries/flow", {"handler": "heima"}, token=token)
    if flow.get("type") == "form":
        flow = _request("/api/config/config_entries/flow/" + flow["flow_id"], {}, token=token)
    if flow.get("type") == "abort" and flow.get("reason") == "single_instance_allowed":
        return  # the backed-up config already holds the entry; its database was reset
    if flow.get("type") != "create_entry":
        raise RuntimeError("Heima config flow did not create the entry: " + str(flow.get("type")))


_ROLES = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    admin_user = await admin.cmd("auth/current_user")
    resident_user = await resident.cmd("auth/current_user")
    assert admin_user["is_admin"]
    await admin.cmd("config/auth/update", user_id=resident_user["id"], group_ids=["system-users"])
    resident_user = await resident.cmd("auth/current_user")
    assert not resident_user["is_admin"]
    person = await admin.cmd("person/create", name="Heima lab resident", user_id=resident_user["id"])
    return {"admin_id": admin_user["id"], "resident_id": resident_user["id"], "person_id": person["id"]}
"""

_REVOKE = r"""
async def scenario(args, session, connect):
    async def revoke(token):
        client = await connect(token)
        listed = await client.cmd("auth/refresh_tokens")
        for item in listed:
            if not item["is_current"]:
                await client.cmd("auth/delete_refresh_token", refresh_token_id=item["id"])
        current = next(item for item in listed if item["is_current"])
        await client.ws.send_json({"id": 999, "type": "auth/delete_refresh_token",
                                   "refresh_token_id": current["id"]})
        await asyncio.sleep(0.2)
        await client.ws.close()
    await revoke(args["resident"])
    admin = await connect(args["admin"])
    if args["person_id"]:
        await admin.cmd("person/delete", person_id=args["person_id"])
    if args["resident_id"]:
        await admin.cmd("config/auth/delete", user_id=args["resident_id"])
    await admin.ws.close()
    await revoke(args["admin"])
    return {"revoked": True}
"""

_TOKEN_STATUS = r"""
async def scenario(args, session, connect):
    status = {}
    for role, token in args.items():
        ws = await session.ws_connect("ws://127.0.0.1:8123/api/websocket")
        await ws.receive_json()
        await ws.send_json({"type": "auth", "access_token": token})
        status[role] = (await ws.receive_json())["type"]
        await ws.close()
    return status
"""


@contextmanager
def lab_session(
    *, configure: Callable[[str], str] | None = None, prefix: str = "heima-lab"
) -> Iterator[LabSession]:
    """Fresh isolated lab with temporary users; always closes and restores it."""
    users = {
        role: LabUser(f"{prefix}-{role}", secrets.token_urlsafe(24))
        for role in ("admin", "resident")
    }
    session = LabSession(users["admin"], users["resident"])
    session.remember(*(user.password for user in users.values()))
    private = Path(tempfile.mkdtemp(prefix="heima-v3-lab-"))
    backup = private / "config"
    original: dict[str, str] | None = None
    try:
        session.run("stop lab", COMPOSE + ["stop"])
        shutil.copytree(CONFIG, backup)
        original = config_fingerprint(backup)
        if configure is not None:
            path = CONFIG / "configuration.yaml"
            path.write_text(configure(path.read_text()))
        for suffix in ("", "-shm", "-wal"):
            (CONFIG / ("heima_v3.sqlite3" + suffix)).unlink(missing_ok=True)
        session.run("start fresh lab", COMPOSE + ["up", "-d"])
        wait_ready()
        for user in users.values():
            session.run(
                "create temporary user",
                [
                    "docker",
                    "exec",
                    CONTAINER,
                    "python",
                    "-m",
                    "homeassistant",
                    "--script",
                    "auth",
                    "-c",
                    "/config",
                    "add",
                    user.username,
                    user.password,
                ],
            )
        session.run("reload auth users", COMPOSE + ["restart"])
        wait_ready()
        for user in users.values():
            for attempt in range(30):
                try:
                    _login(user)
                    break
                except OSError:
                    if attempt == 29:
                        raise
                    time.sleep(2)
            session.remember(user.access_token, user.refresh_token)
        ids = session.in_container("assign roles", _ROLES, session.tokens())
        session.admin.user_id = ids["admin_id"]
        session.resident.user_id = ids["resident_id"]
        session.person_id = ids["person_id"]
        _add_heima(session.admin.access_token)
        print(
            "lab ready: fresh database, Heima entry, temporary admin and resident with Person",
            flush=True,
        )
        yield session
    finally:
        _close(session, backup, original, private)


def _close(
    session: LabSession, backup: Path, original: dict[str, str] | None, private: Path
) -> None:
    logged_in = bool(session.admin.access_token and session.resident.access_token)
    if logged_in:
        try:
            session.in_container(
                "revoke temporary credentials",
                _REVOKE,
                {
                    **session.tokens(),
                    "person_id": session.person_id,
                    "resident_id": session.resident.user_id,
                },
            )
        except Exception as error:  # restore below still removes the temporary users
            print("revocation fell back to config restore:", session.scrub(str(error)), flush=True)
    if original is None:
        shutil.rmtree(private, ignore_errors=True)
        return
    session.run("stop lab for restore", COMPOSE + ["stop"])
    # Empty the directory in place: replacing it leaves Docker Desktop's bind mount stale.
    for child in CONFIG.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    shutil.copytree(backup, CONFIG, dirs_exist_ok=True)
    if config_fingerprint(CONFIG) != original:
        raise RuntimeError(
            "Restored lab config differs from its backup; backup kept in " + str(private)
        )
    session.run("restart restored lab", COMPOSE + ["up", "-d"])
    wait_ready()
    if logged_in:
        status = session.in_container("verify tokens invalid", _TOKEN_STATUS, session.tokens())
        if set(status.values()) != {"auth_invalid"}:
            raise RuntimeError("Temporary token invalidation not verified")
    shutil.rmtree(private)
    print(
        "lab closed: tokens invalid, users and Person removed, config restored byte for byte",
        flush=True,
    )
