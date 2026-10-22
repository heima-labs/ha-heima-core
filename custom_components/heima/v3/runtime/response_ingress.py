"""Generic authenticated answer admission; owner policy follows this boundary."""

from collections.abc import Callable
from dataclasses import dataclass
from secrets import token_hex
from typing import Literal

from ..contracts.fact_sources import UserActor
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.response_ingress import ResponseRequestDeclaration, VerifiedResponse

type ResponseRejection = Literal[
    "unauthenticated",
    "duplicate",
    "unknown_request",
    "expired",
    "unknown_action",
    "unauthorized_actor",
]


@dataclass(frozen=True, slots=True)
class _ActiveRequest:
    declaration: ResponseRequestDeclaration
    monotonic_deadline_ns: int | None


class ResponseIngress:
    """Accept only HA-authenticated actors from the host's trusted verification port."""

    def __init__(self, authenticate_ha_user: Callable[[str], UserActor | None]) -> None:
        if not callable(authenticate_ha_user):
            raise TypeError("Response ingress needs HA authentication")
        self._authenticate = authenticate_ha_user
        self._active: dict[str, _ActiveRequest] = {}
        self._closed: set[str] = set()
        self._seen_reports: set[tuple[str, str]] = set()

    def declare(
        self,
        declaration: ResponseRequestDeclaration,
        *,
        monotonic_deadline_ns: int | None,
    ) -> None:
        if type(declaration) is not ResponseRequestDeclaration:
            raise TypeError("Response ingress needs a typed declaration")
        declaration.__post_init__()
        if declaration.request_id in self._closed:
            raise ValueError("Closed response request id cannot reopen")
        if declaration.expires_at is None:
            if monotonic_deadline_ns is not None:
                raise ValueError("Open-ended response request has a deadline")
        elif type(monotonic_deadline_ns) is not int or monotonic_deadline_ns < 0:
            raise ValueError("Expiring response request needs monotonic deadline")
        active = _ActiveRequest(declaration, monotonic_deadline_ns)
        old = self._active.get(declaration.request_id)
        if old is not None and old != active:
            raise ValueError("Response request identity cannot change")
        self._active[declaration.request_id] = active

    def withdraw(self, request_id: str) -> None:
        if type(request_id) is not str or not request_id:
            raise ValueError("Response withdrawal needs request id")
        self._active.pop(request_id, None)
        self._closed.add(request_id)
        self._seen_reports = {key for key in self._seen_reports if key[0] != request_id}

    def receive(
        self,
        *,
        request_id: str,
        action: str,
        ha_user_id: str,
        report_id: str,
        received_at: EvidenceInstant,
        monotonic_ns: int,
    ) -> VerifiedResponse | ResponseRejection:
        parse_instant(received_at)
        if any(
            type(value) is not str or not value
            for value in (
                request_id,
                action,
                ha_user_id,
                report_id,
            )
        ):
            raise ValueError("Response ingress needs nonempty primitive identities")
        if type(monotonic_ns) is not int or monotonic_ns < 0:
            raise ValueError("Response ingress needs monotonic time")
        actor = self._authenticate(ha_user_id)
        if actor is None:
            return "unauthenticated"
        if type(actor) is not UserActor:
            raise TypeError("HA authentication port returned an invalid actor")
        active = self._active.get(request_id)
        if active is None:
            return "unknown_request"
        if (
            active.monotonic_deadline_ns is not None
            and monotonic_ns >= active.monotonic_deadline_ns
        ):
            return "expired"
        if action not in active.declaration.allowed_actions:
            return "unknown_action"
        if not (
            (
                "resident" in active.declaration.admitted_actors
                and actor.household_role == "resident"
            )
            or ("admin" in active.declaration.admitted_actors and actor.ha_admin)
        ):
            return "unauthorized_actor"
        report_key = (request_id, report_id)
        if report_key in self._seen_reports:
            return "duplicate"
        self._seen_reports.add(report_key)
        return VerifiedResponse(
            request_id,
            active.declaration.owner_id,
            action,
            actor,
            ha_user_id,
            token_hex(32),
            received_at,
            token_hex(32),
        )
